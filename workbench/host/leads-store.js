/**
 * Demand Radar lead-store adapter for the workbench.
 *
 * The file remains the only source of truth. Mutations are applied to a fresh
 * read of that file, written to a sibling temporary file, and atomically
 * renamed into place. A successful response always contains the snapshot that
 * was read back from disk after the rename.
 */
import { createHash, randomBytes } from 'node:crypto';
import { promises as fsp } from 'node:fs';
import path from 'node:path';

export const LEAD_STATUSES = Object.freeze([
  'new',
  'reviewing',
  'contacted',
  'replied',
  'qualified',
  'won',
  'ignored',
]);

const STATUS_SET = new Set(LEAD_STATUSES);
const MAX_NOTE_LENGTH = 1000;
const MAX_WRITE_ATTEMPTS = 6;
const ALLOWED_UPDATE_KEYS = new Set(['id', 'status', 'note']);

export class LeadStoreError extends Error {
  /**
   * @param {string} code Stable machine-readable error code.
   * @param {string} message Human-readable explanation.
   * @param {number} [status=400] Suggested HTTP status.
   */
  constructor(code, message, status = 400) {
    super(message);
    this.name = 'LeadStoreError';
    this.code = code;
    this.status = status;
  }
}

function toUtcIso(date) {
  return date.toISOString().replace(/\.\d{3}Z$/, 'Z');
}

function pad2(value) {
  return String(value).padStart(2, '0');
}

function localMinuteStamp(date) {
  return [
    date.getFullYear(),
    '-',
    pad2(date.getMonth() + 1),
    '-',
    pad2(date.getDate()),
    ' ',
    pad2(date.getHours()),
    ':',
    pad2(date.getMinutes()),
  ].join('');
}

function serializeLeads(data) {
  return `${JSON.stringify(data, null, 2)}\n`;
}

function hashRaw(raw) {
  return createHash('sha256').update(raw).digest('hex');
}

function isRecord(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function normalizeNote(value) {
  if (typeof value !== 'string') {
    throw new LeadStoreError('INVALID_NOTE', '跟进记录必须是文本。', 400);
  }
  const cleaned = value
    .replace(/\r\n?/g, '\n')
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, '')
    .split('\n')
    .map(line => line.replace(/[ \t\f\v]+/g, ' ').trim())
    .join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
  if (!cleaned) {
    throw new LeadStoreError('EMPTY_NOTE', '跟进记录不能为空。', 400);
  }
  if (Array.from(cleaned).length > MAX_NOTE_LENGTH) {
    throw new LeadStoreError('NOTE_TOO_LONG', `单条跟进记录不能超过 ${MAX_NOTE_LENGTH} 个字符。`, 400);
  }
  return cleaned;
}

function normalizeStatus(value) {
  const status = typeof value === 'string' ? value.trim().toLowerCase() : '';
  if (!STATUS_SET.has(status)) {
    throw new LeadStoreError(
      'INVALID_STATUS',
      `不支持的跟进状态：${String(value)}。允许：${LEAD_STATUSES.join(' / ')}。`,
      400,
    );
  }
  return status;
}

function normalizeUpdatePayload(payload) {
  if (!isRecord(payload)) {
    throw new LeadStoreError('INVALID_REQUEST', '请求体必须是一个 JSON 对象。', 400);
  }
  for (const key of Object.keys(payload)) {
    if (!ALLOWED_UPDATE_KEYS.has(key)) {
      throw new LeadStoreError('UNSUPPORTED_FIELD', `不支持修改字段：${key}。`, 400);
    }
  }
  const id = typeof payload.id === 'string' ? payload.id.trim() : '';
  if (!id) {
    throw new LeadStoreError('LEAD_ID_REQUIRED', '必须提供线索 id。', 400);
  }
  const hasStatus = Object.hasOwn(payload, 'status');
  const hasNote = Object.hasOwn(payload, 'note');
  if (!hasStatus && !hasNote) {
    throw new LeadStoreError('NOTHING_TO_UPDATE', '至少需要修改跟进状态或追加一条跟进记录。', 400);
  }
  return {
    id,
    ...(hasStatus ? { status: normalizeStatus(payload.status) } : {}),
    ...(hasNote ? { note: normalizeNote(payload.note) } : {}),
  };
}

/**
 * Create a store bound to one leads.json file.
 *
 * @param {string} filePath Absolute path of the real Demand Radar lead store.
 * @param {{ now?: () => Date }} [options] Clock injection used by tests.
 */
export function createLeadStore(filePath, options = {}) {
  if (typeof filePath !== 'string' || !filePath.trim()) {
    throw new TypeError('createLeadStore requires a non-empty filePath');
  }
  const absolutePath = path.resolve(filePath);
  const directory = path.dirname(absolutePath);
  const baseName = path.basename(absolutePath);
  const now = typeof options.now === 'function' ? options.now : () => new Date();
  let queue = Promise.resolve();

  async function readRaw() {
    let raw;
    let stat;
    try {
      raw = await fsp.readFile(absolutePath);
      stat = await fsp.stat(absolutePath);
    } catch (error) {
      if (error && error.code === 'ENOENT') {
        throw new LeadStoreError('LEADS_NOT_FOUND', `找不到真实线索库：${absolutePath}`, 404);
      }
      if (error && (error.code === 'EACCES' || error.code === 'EPERM')) {
        throw new LeadStoreError('LEADS_UNREADABLE', `没有权限读取真实线索库：${absolutePath}`, 403);
      }
      throw new LeadStoreError('LEADS_READ_FAILED', `读取线索库失败：${absolutePath}`, 500);
    }
    return { raw, stat };
  }

  function parseData(raw) {
    let data;
    try {
      data = JSON.parse(raw.toString('utf8').replace(/^\uFEFF/, ''));
    } catch {
      throw new LeadStoreError('LEADS_INVALID_JSON', `线索库不是有效的 JSON：${absolutePath}`, 422);
    }
    if (!isRecord(data) || !Array.isArray(data.leads)) {
      throw new LeadStoreError(
        'LEADS_INVALID_DATA',
        `线索库结构无效：缺少 leads 数组（${absolutePath}）。`,
        422,
      );
    }
    return data;
  }

  async function readSnapshot() {
    const { raw, stat } = await readRaw();
    const data = parseData(raw);
    return {
      leads: data.leads,
      version: data.version ?? 1,
      dataUpdatedAt: typeof data.updated_at === 'string' ? data.updated_at : null,
      revision: hashRaw(raw),
      file: {
        path: absolutePath,
        mtime: stat.mtime.toISOString(),
        size: stat.size,
      },
      generatedAt: now().toISOString(),
    };
  }

  function applyUpdate(data, update, date) {
    const index = data.leads.findIndex(lead => isRecord(lead) && lead.id === update.id);
    if (index === -1) {
      throw new LeadStoreError('LEAD_NOT_FOUND', `找不到线索：${update.id}`, 404);
    }
    const lead = data.leads[index];
    const timestamp = toUtcIso(date);
    if (Object.hasOwn(update, 'status')) {
      lead.status = update.status;
    }
    if (Object.hasOwn(update, 'note')) {
      const previous = typeof lead.notes === 'string' ? lead.notes.trim() : '';
      const line = `[${localMinuteStamp(date)}] ${update.note}`;
      lead.notes = previous ? `${previous}\n${line}` : line;
    }
    lead.updated_at = timestamp;
    data.version = 1;
    data.updated_at = timestamp;
  }

  async function performUpdate(update) {
    for (let attempt = 0; attempt < MAX_WRITE_ATTEMPTS; attempt += 1) {
      const { raw } = await readRaw();
      const data = parseData(raw);
      const date = now();
      applyUpdate(data, update, date);
      const serialized = serializeLeads(data);
      const tempPath = path.join(
        directory,
        `.${baseName}.${process.pid}.${randomBytes(6).toString('hex')}.tmp`,
      );
      let moved = false;
      try {
        await fsp.writeFile(tempPath, serialized, { encoding: 'utf8' });

        // A CLI command may have replaced the file while this request was
        // preparing its write. Re-read the only source of truth and reapply the
        // same user intent to the newer contents instead of overwriting it.
        const current = await readRaw();
        if (!current.raw.equals(raw)) {
          continue;
        }

        try {
          await fsp.rename(tempPath, absolutePath);
          moved = true;
        } catch (error) {
          if (
            error &&
            ['EPERM', 'EBUSY', 'EACCES'].includes(error.code) &&
            attempt < MAX_WRITE_ATTEMPTS - 1
          ) {
            await delay(20 * (attempt + 1));
            continue;
          }
          throw error;
        }

        const snapshot = await readSnapshot();
        return { ...snapshot, updatedLeadId: update.id };
      } catch (error) {
        if (error instanceof LeadStoreError) throw error;
        throw new LeadStoreError(
          'LEADS_WRITE_FAILED',
          `写入线索库失败：${absolutePath}${error && error.code ? `（${error.code}）` : ''}`,
          500,
        );
      } finally {
        if (!moved) {
          await fsp.rm(tempPath, { force: true }).catch(() => {});
        }
      }
    }
    throw new LeadStoreError('LEADS_BUSY', '线索库正在被频繁更新，请稍后重试。', 409);
  }

  /**
   * Serialize writes made by this Host process. The queue is deliberately
   * promise-based: a rejected request never poisons later requests.
   *
   * @param {unknown} payload Request body.
   */
  async function updateLead(payload) {
    const update = normalizeUpdatePayload(payload);
    const run = queue.then(() => performUpdate(update));
    queue = run.catch(() => {});
    return await run;
  }

  return {
    filePath: absolutePath,
    readSnapshot,
    updateLead,
  };
}
