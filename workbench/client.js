window.__ModuleLoader__.load({
  id: 'dsh-plugin-demand-radar-workbench',
  factory(require) {
    'use strict';

    const React = require('react');
    const h = React.createElement;
    const { Fragment, useCallback, useEffect, useId, useMemo, useRef, useState } = React;

    const NS = 'demandradar.workbench';
    const PANEL_ID = 'dsh-view-demandradar-workbench';
    const API_PATH = '/api/dsh-demand-radar-workbench/leads';
    const ACQUISITION_API_PATH = '/api/dsh-demand-radar-workbench/acquisition';
    const EXPECTED_FILE = 'leads.json';
    const POLL_MS = 2000;
    const NOTE_LIMIT = 1000;
    const CSS = ".dr-page,\n.dr-page *,\n.dr-page *::before,\n.dr-page *::after {\n  box-sizing: border-box;\n}\n\n.dr-page {\n  height: 100%;\n  min-height: 0;\n  overflow: auto;\n  background: var(--dsw-alias-bg-base);\n  color: var(--dsw-alias-label-primary);\n  font-size: 14px;\n  line-height: 1.6;\n  scrollbar-gutter: stable;\n}\n\n.dr-page button,\n.dr-page input,\n.dr-page textarea,\n.dr-page select {\n  font: inherit;\n  color: inherit;\n}\n\n.dr-page button:focus-visible,\n.dr-page a:focus-visible {\n  outline: 2px solid var(--dsw-alias-brand-primary);\n  outline-offset: 2px;\n}\n\n.dr-content {\n  display: flex;\n  flex-direction: column;\n  gap: 16px;\n  width: 100%;\n  max-width: 1440px;\n  min-height: 100%;\n  margin: 0 auto;\n  padding: 28px clamp(18px, 3.2vw, 40px) 36px;\n}\n\nhtml[data-platform='darwin'] .dr-content {\n  padding-top: calc(28px + var(--dsh-frame-top-clearance, 0px));\n}\n\n.dr-header {\n  display: flex;\n  flex: none;\n  flex-wrap: wrap;\n  align-items: flex-start;\n  justify-content: space-between;\n  gap: 14px 20px;\n}\n\n.dr-identity {\n  display: flex;\n  flex: 1 1 460px;\n  align-items: flex-start;\n  gap: 12px;\n  min-width: 0;\n}\n\n.dr-logo {\n  display: inline-flex;\n  flex: none;\n  align-items: center;\n  justify-content: center;\n  width: 40px;\n  height: 40px;\n  border: 1px solid color-mix(in srgb, var(--dsw-alias-brand-primary) 20%, transparent);\n  border-radius: 12px;\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, var(--dsw-alias-bg-layer-1));\n  color: var(--dsw-alias-brand-primary);\n}\n\n.dr-identityText {\n  display: flex;\n  flex-direction: column;\n  min-width: 0;\n}\n\n.dr-title {\n  margin: 0;\n  font-size: 20px;\n  line-height: 28px;\n  font-weight: 600;\n  letter-spacing: -0.01em;\n}\n\n.dr-subtitle {\n  margin: 2px 0 8px;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 13px;\n  line-height: 1.55;\n}\n\n.dr-source {\n  display: inline-flex;\n  align-items: center;\n  gap: 6px;\n  max-width: 100%;\n  min-width: 0;\n  padding: 4px 8px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 8px;\n  background: var(--dsw-alias-bg-layer-1);\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.5;\n}\n\n.dr-sourceLabel {\n  flex: none;\n}\n\n.dr-sourcePath {\n  min-width: 0;\n  overflow: hidden;\n  color: var(--dsw-alias-label-primary);\n  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;\n  font-size: 11.5px;\n  text-overflow: ellipsis;\n  white-space: nowrap;\n  direction: ltr;\n  unicode-bidi: plaintext;\n}\n\n.dr-headerActions {\n  display: flex;\n  flex: none;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 9px;\n}\n\n.dr-acq {\n  display: flex;\n  flex-direction: column;\n  gap: 11px;\n  padding: 16px 18px;\n  border: 1px solid color-mix(in srgb, var(--dsw-alias-brand-primary) 28%, var(--dsw-alias-border-l1));\n  border-radius: 14px;\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 4%, var(--dsw-alias-bg-layer-1));\n}\n\n.dr-acqHead {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: flex-start;\n  justify-content: space-between;\n  gap: 8px 16px;\n}\n\n.dr-acqIdentity {\n  display: flex;\n  flex: 1 1 420px;\n  align-items: flex-start;\n  gap: 11px;\n  min-width: 0;\n}\n\n.dr-acqIcon {\n  display: inline-flex;\n  flex: none;\n  align-items: center;\n  justify-content: center;\n  width: 34px;\n  height: 34px;\n  border: 1px solid color-mix(in srgb, var(--dsw-alias-brand-primary) 24%, transparent);\n  border-radius: 10px;\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, var(--dsw-alias-bg-layer-1));\n  color: var(--dsw-alias-brand-primary);\n}\n\n.dr-acqHeading {\n  min-width: 0;\n}\n\n.dr-acqTitle {\n  margin: 0;\n  font-size: 16px;\n  line-height: 24px;\n  font-weight: 600;\n}\n\n.dr-acqSubtitle {\n  margin: 1px 0 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12.5px;\n  line-height: 1.55;\n}\n\n.dr-acqForm {\n  display: grid;\n  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);\n  gap: 10px 14px;\n  padding-top: 12px;\n  border-top: 1px solid var(--dsw-alias-border-l1);\n}\n\n.dr-acqField {\n  display: flex;\n  flex-direction: column;\n  gap: 5px;\n  min-width: 0;\n}\n\n.dr-acqField--wide {\n  grid-column: 1 / -1;\n}\n\n.dr-acqLabel {\n  display: flex;\n  align-items: center;\n  gap: 3px;\n  color: var(--dsw-alias-label-primary);\n  font-size: 12.5px;\n  font-weight: 500;\n  line-height: 1.5;\n}\n\n.dr-acqRequired {\n  color: var(--dsw-alias-state-error-primary);\n  font-weight: 600;\n}\n\n.dr-acqInput {\n  width: 100%;\n  height: 36px;\n  padding: 0 10px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 9px;\n  outline: none;\n  background: var(--dsw-alias-bg-base);\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n}\n\n.dr-acqInput--area {\n  height: auto;\n  min-height: 58px;\n  padding: 8px 10px;\n  line-height: 1.6;\n  resize: vertical;\n}\n\n.dr-acqInput::placeholder {\n  color: var(--dsw-alias-label-secondary);\n  opacity: 0.85;\n}\n\n.dr-acqInput:hover {\n  border-color: var(--dsw-alias-border-l2);\n}\n\n.dr-acqInput:focus {\n  border-color: var(--dsw-alias-brand-primary);\n  box-shadow: 0 0 0 2px color-mix(in srgb, var(--dsw-alias-brand-primary) 16%, transparent);\n}\n\n.dr-acqInput:disabled {\n  opacity: 0.6;\n}\n\n.dr-acqFieldHint {\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n  line-height: 1.5;\n}\n\n.dr-acqFormActions {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  grid-column: 1 / -1;\n  gap: 8px 12px;\n}\n\n.dr-acqSummary {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  justify-content: space-between;\n  gap: 9px 16px;\n  padding: 11px 12px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 10px;\n  background: var(--dsw-alias-bg-layer-1);\n}\n\n.dr-acqSummaryText {\n  flex: 1 1 280px;\n  min-width: 0;\n}\n\n.dr-acqSummaryProduct {\n  margin: 0;\n  font-size: 13px;\n  font-weight: 500;\n  line-height: 1.55;\n  overflow-wrap: anywhere;\n}\n\n.dr-acqSummaryMeta {\n  margin: 2px 0 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.5;\n  overflow-wrap: anywhere;\n}\n\n.dr-acqStatus {\n  display: flex;\n  align-items: flex-start;\n  gap: 9px;\n  padding: 10px 11px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 10px;\n  background: var(--dsw-alias-bg-layer-1);\n  font-size: 12.5px;\n}\n\n.dr-acqStatus--active {\n  border-color: color-mix(in srgb, var(--dsw-alias-brand-primary) 28%, var(--dsw-alias-border-l1));\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 6%, var(--dsw-alias-bg-layer-1));\n}\n\n.dr-acqStatus--success {\n  border-color: color-mix(in srgb, var(--dsw-alias-state-success-primary) 30%, var(--dsw-alias-border-l1));\n  background: color-mix(in srgb, var(--dsw-alias-state-success-primary) 6%, var(--dsw-alias-bg-layer-1));\n}\n\n.dr-acqStatus--error {\n  border-color: color-mix(in srgb, var(--dsw-alias-state-error-primary) 32%, var(--dsw-alias-border-l1));\n  background: color-mix(in srgb, var(--dsw-alias-state-error-primary) 6%, var(--dsw-alias-bg-layer-1));\n}\n\n.dr-acqStatusIcon {\n  display: flex;\n  flex: none;\n  align-items: center;\n  justify-content: center;\n  min-width: 18px;\n  height: 20px;\n  color: var(--dsw-alias-label-secondary);\n}\n\n.dr-acqStatus--active .dr-acqStatusIcon {\n  color: var(--dsw-alias-brand-primary);\n}\n\n.dr-acqStatus--success .dr-acqStatusIcon {\n  color: var(--dsw-alias-state-success-primary);\n}\n\n.dr-acqStatus--error .dr-acqStatusIcon {\n  color: var(--dsw-alias-state-error-primary);\n}\n\n.dr-acqStatusBody {\n  flex: 1;\n  min-width: 0;\n}\n\n.dr-acqStatusText {\n  margin: 0;\n  color: var(--dsw-alias-label-primary);\n  font-weight: 500;\n  line-height: 1.6;\n  overflow-wrap: anywhere;\n}\n\n.dr-acqStatusHint {\n  margin: 3px 0 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.55;\n  overflow-wrap: anywhere;\n}\n\n.dr-acqBanner {\n  display: flex;\n  align-items: flex-start;\n  gap: 8px;\n  padding: 8px 10px;\n  border: 1px solid color-mix(in srgb, var(--dsw-alias-state-error-primary) 32%, var(--dsw-alias-border-l1));\n  border-radius: 9px;\n  background: color-mix(in srgb, var(--dsw-alias-state-error-primary) 6%, var(--dsw-alias-bg-layer-1));\n  color: var(--dsw-alias-label-primary);\n  font-size: 12.5px;\n  line-height: 1.55;\n}\n\n.dr-acqBanner > svg {\n  flex: none;\n  margin-top: 2px;\n  color: var(--dsw-alias-state-error-primary);\n}\n\n.dr-acqBannerText {\n  flex: 1;\n  min-width: 0;\n  overflow-wrap: anywhere;\n}\n\n.dr-acqUsage {\n  margin: 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n  line-height: 1.5;\n}\n\n.dr-acqLoading {\n  margin: 0;\n}\n\n.dr-sync {\n  display: inline-flex;\n  align-items: center;\n  gap: 7px;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  white-space: nowrap;\n}\n\n.dr-syncDot {\n  flex: none;\n  width: 7px;\n  height: 7px;\n  border-radius: 50%;\n  background: var(--dsw-alias-state-success-primary);\n  box-shadow: 0 0 0 3px color-mix(in srgb, var(--dsw-alias-state-success-primary) 18%, transparent);\n}\n\n.dr-syncDot--warn {\n  background: var(--dsw-alias-state-warn-primary);\n  box-shadow: 0 0 0 3px color-mix(in srgb, var(--dsw-alias-state-warn-primary) 18%, transparent);\n}\n\n.dr-syncDot--loading {\n  background: var(--dsw-alias-state-idle-primary);\n  box-shadow: none;\n}\n\n.dr-button {\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  gap: 6px;\n  height: 32px;\n  padding: 0 12px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 8px;\n  background: var(--dsw-alias-bg-layer-1);\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n  line-height: 1;\n  white-space: nowrap;\n  cursor: pointer;\n}\n\n.dr-button:hover {\n  border-color: var(--dsw-alias-border-l2);\n  background: color-mix(in srgb, var(--dsw-alias-label-primary) 6%, var(--dsw-alias-bg-layer-1));\n}\n\n.dr-button:disabled {\n  opacity: 0.45;\n  cursor: default;\n}\n\n.dr-button:disabled:hover {\n  border-color: var(--dsw-alias-border-l1);\n  background: var(--dsw-alias-bg-layer-1);\n}\n\n.dr-button--primary {\n  border-color: var(--dsw-alias-label-primary);\n  background: var(--dsw-alias-label-primary);\n  color: var(--dsw-alias-bg-base);\n}\n\n.dr-button--primary:hover {\n  border-color: var(--dsw-alias-label-primary);\n  background: var(--dsw-alias-label-primary);\n  opacity: 0.88;\n}\n\n.dr-button--primary:disabled:hover {\n  border-color: var(--dsw-alias-label-primary);\n  background: var(--dsw-alias-label-primary);\n}\n\n.dr-linkButton {\n  padding: 3px 6px;\n  border: 0;\n  border-radius: 6px;\n  background: transparent;\n  color: var(--dsw-alias-brand-primary);\n  font-size: 12px;\n  line-height: 1.4;\n  cursor: pointer;\n}\n\n.dr-linkButton:hover {\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 9%, transparent);\n}\n\n.dr-linkButton:disabled {\n  opacity: 0.45;\n  cursor: default;\n}\n\n.dr-spinner {\n  display: inline-block;\n  flex: none;\n  width: 13px;\n  height: 13px;\n  border: 2px solid color-mix(in srgb, currentColor 28%, transparent);\n  border-top-color: currentColor;\n  border-radius: 50%;\n  animation: dr-spin 0.8s linear infinite;\n}\n\n.dr-loadingBar {\n  position: relative;\n  flex: none;\n  height: 3px;\n  overflow: hidden;\n  border-radius: 999px;\n  background: color-mix(in srgb, var(--dsw-alias-label-primary) 8%, transparent);\n}\n\n.dr-loadingBar::after {\n  position: absolute;\n  top: 0;\n  bottom: 0;\n  left: -35%;\n  width: 35%;\n  border-radius: inherit;\n  background: var(--dsw-alias-brand-primary);\n  content: '';\n  animation: dr-indeterminate 1.25s ease-in-out infinite;\n}\n\n@keyframes dr-spin {\n  to {\n    transform: rotate(360deg);\n  }\n}\n\n@keyframes dr-indeterminate {\n  from {\n    left: -35%;\n  }\n\n  to {\n    left: 100%;\n  }\n}\n\n.dr-kpis {\n  display: grid;\n  flex: none;\n  grid-template-columns: repeat(4, minmax(0, 1fr));\n  gap: 12px;\n}\n\n.dr-kpi {\n  display: flex;\n  flex-direction: column;\n  gap: 2px;\n  min-width: 0;\n  padding: 12px 14px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 12px;\n  background: var(--dsw-alias-bg-layer-1);\n}\n\n.dr-kpiLabel {\n  display: flex;\n  align-items: center;\n  gap: 6px;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.5;\n}\n\n.dr-kpiDot {\n  flex: none;\n  width: 6px;\n  height: 6px;\n  border-radius: 50%;\n  background: var(--dsw-alias-state-idle-primary);\n}\n\n.dr-kpiDot--warn {\n  background: var(--dsw-alias-state-warn-primary);\n}\n\n.dr-kpiDot--success {\n  background: var(--dsw-alias-state-success-primary);\n}\n\n.dr-kpiDot--brand {\n  background: var(--dsw-alias-brand-primary);\n}\n\n.dr-kpiValue {\n  font-size: 26px;\n  line-height: 34px;\n  font-weight: 600;\n  font-variant-numeric: tabular-nums;\n  letter-spacing: -0.02em;\n}\n\n.dr-kpiHint {\n  overflow: hidden;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.5;\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n\n.dr-filters {\n  display: flex;\n  flex: none;\n  flex-direction: column;\n  gap: 11px;\n  padding: 12px 14px 14px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 12px;\n  background: var(--dsw-alias-bg-layer-1);\n}\n\n.dr-filtersHead {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  justify-content: space-between;\n  gap: 6px 10px;\n}\n\n.dr-filtersTitleWrap {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 4px 8px;\n  min-width: 0;\n}\n\n.dr-filtersTitle {\n  margin: 0;\n  font-size: 13px;\n  line-height: 1.5;\n  font-weight: 600;\n}\n\n.dr-filtersCount {\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n}\n\n.dr-chipGroups {\n  display: grid;\n  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));\n  gap: 11px 18px;\n  align-items: start;\n}\n\n.dr-chipGroup {\n  min-width: 0;\n}\n\n.dr-chipGroupLabel {\n  margin-bottom: 5px;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 18px;\n}\n\n.dr-chipRow {\n  display: flex;\n  flex-wrap: wrap;\n  gap: 6px;\n}\n\n.dr-chip {\n  display: inline-flex;\n  align-items: center;\n  gap: 6px;\n  height: 26px;\n  padding: 0 8px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 8px;\n  background: var(--dsw-alias-bg-layer-2);\n  color: var(--dsw-alias-label-primary);\n  font-size: 12px;\n  line-height: 1;\n  white-space: nowrap;\n  cursor: pointer;\n}\n\n.dr-chip:hover {\n  border-color: var(--dsw-alias-border-l2);\n  background: color-mix(in srgb, var(--dsw-alias-label-primary) 5%, var(--dsw-alias-bg-layer-2));\n}\n\n.dr-chip--active {\n  border-color: var(--dsw-alias-label-primary);\n  background: var(--dsw-alias-label-primary);\n  color: var(--dsw-alias-bg-base);\n}\n\n.dr-chip--active:hover {\n  border-color: var(--dsw-alias-label-primary);\n  background: var(--dsw-alias-label-primary);\n}\n\n.dr-chipCount {\n  min-width: 20px;\n  padding: 2px 5px;\n  border-radius: 999px;\n  background: color-mix(in srgb, var(--dsw-alias-label-primary) 8%, transparent);\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11px;\n  line-height: 1.4;\n  font-variant-numeric: tabular-nums;\n  text-align: center;\n}\n\n.dr-chip--active .dr-chipCount {\n  background: color-mix(in srgb, var(--dsw-alias-bg-base) 20%, transparent);\n  color: var(--dsw-alias-bg-base);\n}\n\n.dr-errorBanner {\n  display: flex;\n  flex: none;\n  align-items: flex-start;\n  gap: 9px;\n  padding: 10px 12px;\n  border: 1px solid color-mix(in srgb, var(--dsw-alias-state-error-primary) 30%, transparent);\n  border-radius: 10px;\n  background: color-mix(in srgb, var(--dsw-alias-state-error-primary) 9%, transparent);\n  color: var(--dsw-alias-state-error-primary);\n  font-size: 12.5px;\n  line-height: 1.6;\n}\n\n.dr-errorBanner > .dr-errorBannerText {\n  flex: 1;\n  min-width: 0;\n  overflow-wrap: anywhere;\n}\n\n.dr-errorBanner .dr-linkButton {\n  flex: none;\n  color: inherit;\n}\n\n.dr-errorBanner .dr-linkButton:hover {\n  background: color-mix(in srgb, var(--dsw-alias-state-error-primary) 12%, transparent);\n}\n\n.dr-initialError {\n  display: flex;\n  flex-direction: column;\n  align-items: center;\n  justify-content: center;\n  gap: 9px;\n  min-height: 320px;\n  padding: 26px 20px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 14px;\n  background: var(--dsw-alias-bg-layer-1);\n  text-align: center;\n}\n\n.dr-initialErrorIcon {\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  width: 46px;\n  height: 46px;\n  margin-bottom: 3px;\n  border-radius: 50%;\n  background: color-mix(in srgb, var(--dsw-alias-state-error-primary) 11%, transparent);\n  color: var(--dsw-alias-state-error-primary);\n}\n\n.dr-workspace {\n  display: grid;\n  flex: none;\n  grid-template-columns: minmax(300px, 0.82fr) minmax(0, 1.45fr);\n  gap: 14px;\n  height: clamp(500px, 58vh, 760px);\n  min-height: 500px;\n  align-items: stretch;\n}\n\n.dr-card {\n  display: flex;\n  flex-direction: column;\n  min-width: 0;\n  min-height: 0;\n  overflow: hidden;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 14px;\n  background: var(--dsw-alias-bg-layer-1);\n}\n\n.dr-cardHeader {\n  display: flex;\n  flex: none;\n  flex-direction: column;\n  gap: 10px;\n  padding: 14px 14px 12px;\n  border-bottom: 1px solid var(--dsw-alias-border-l1);\n}\n\n.dr-search {\n  position: relative;\n  display: flex;\n  align-items: center;\n}\n\n.dr-searchIcon {\n  position: absolute;\n  left: 10px;\n  display: flex;\n  color: var(--dsw-alias-label-secondary);\n  pointer-events: none;\n}\n\n.dr-input {\n  width: 100%;\n  height: 36px;\n  padding: 0 34px 0 33px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 9px;\n  outline: none;\n  background: var(--dsw-alias-bg-layer-2);\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n}\n\n.dr-input::placeholder {\n  color: var(--dsw-alias-label-secondary);\n  opacity: 0.85;\n}\n\n.dr-input:hover {\n  border-color: var(--dsw-alias-border-l2);\n}\n\n.dr-input:focus {\n  border-color: var(--dsw-alias-brand-primary);\n  box-shadow: 0 0 0 2px color-mix(in srgb, var(--dsw-alias-brand-primary) 18%, transparent);\n}\n\n.dr-searchClear {\n  position: absolute;\n  right: 4px;\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  width: 28px;\n  height: 28px;\n  padding: 0;\n  border: 0;\n  border-radius: 7px;\n  background: transparent;\n  color: var(--dsw-alias-label-secondary);\n  cursor: pointer;\n}\n\n.dr-searchClear:hover {\n  background: color-mix(in srgb, var(--dsw-alias-label-primary) 7%, transparent);\n  color: var(--dsw-alias-label-primary);\n}\n\n.dr-listTools {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  justify-content: space-between;\n  gap: 7px 10px;\n  min-width: 0;\n}\n\n.dr-resultCount {\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.5;\n  font-variant-numeric: tabular-nums;\n}\n\n.dr-sort {\n  display: flex;\n  align-items: center;\n  gap: 6px;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n}\n\n.dr-selectWrap {\n  position: relative;\n  display: inline-flex;\n  align-items: center;\n  min-width: 0;\n}\n\n.dr-selectArrow {\n  position: absolute;\n  right: 8px;\n  display: flex;\n  color: var(--dsw-alias-label-secondary);\n  pointer-events: none;\n}\n\n.dr-select {\n  max-width: 100%;\n  height: 32px;\n  padding: 0 28px 0 10px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 8px;\n  outline: none;\n  background: var(--dsw-alias-bg-layer-2);\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n  line-height: 1.2;\n  cursor: pointer;\n  appearance: none;\n  -webkit-appearance: none;\n}\n\n.dr-select--compact {\n  height: 28px;\n  padding: 0 26px 0 8px;\n  font-size: 12px;\n}\n\n.dr-select:hover {\n  border-color: var(--dsw-alias-border-l2);\n}\n\n.dr-select:focus-visible {\n  border-color: var(--dsw-alias-brand-primary);\n  box-shadow: 0 0 0 2px color-mix(in srgb, var(--dsw-alias-brand-primary) 18%, transparent);\n}\n\n.dr-select:disabled {\n  opacity: 0.55;\n  cursor: default;\n}\n\n.dr-select option {\n  background: var(--dsw-alias-bg-layer-1);\n  color: var(--dsw-alias-label-primary);\n}\n\n.dr-listRegion {\n  flex: 1;\n  min-height: 0;\n  overflow: auto;\n  padding: 8px;\n  scrollbar-gutter: stable;\n}\n\n.dr-list {\n  display: flex;\n  flex-direction: column;\n  gap: 3px;\n  margin: 0;\n  padding: 0;\n  list-style: none;\n}\n\n.dr-listItem {\n  margin: 0;\n  padding: 0;\n}\n\n.dr-item {\n  display: flex;\n  flex-direction: column;\n  gap: 6px;\n  width: 100%;\n  min-width: 0;\n  padding: 10px 10px 10px 11px;\n  border: 1px solid transparent;\n  border-left: 3px solid transparent;\n  border-radius: 10px;\n  background: transparent;\n  color: inherit;\n  text-align: left;\n  cursor: pointer;\n}\n\n.dr-item:hover {\n  background: color-mix(in srgb, var(--dsw-alias-label-primary) 4%, transparent);\n}\n\n.dr-item--selected {\n  border-color: var(--dsw-alias-border-l1);\n  border-left-color: var(--dsw-alias-brand-primary);\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 8%, var(--dsw-alias-bg-layer-1));\n}\n\n.dr-item--selected:hover {\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 11%, var(--dsw-alias-bg-layer-1));\n}\n\n.dr-itemTop {\n  display: flex;\n  align-items: flex-start;\n  gap: 8px;\n  min-width: 0;\n}\n\n.dr-itemTitle {\n  display: -webkit-box;\n  flex: 1;\n  min-width: 0;\n  overflow: hidden;\n  color: var(--dsw-alias-label-primary);\n  font-size: 14px;\n  line-height: 1.45;\n  font-weight: 500;\n  overflow-wrap: anywhere;\n  -webkit-box-orient: vertical;\n  -webkit-line-clamp: 2;\n}\n\n.dr-itemScore {\n  display: inline-flex;\n  flex: none;\n  align-items: center;\n  gap: 4px;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.4;\n  font-variant-numeric: tabular-nums;\n}\n\n.dr-itemScoreValue {\n  min-width: 20px;\n  color: var(--dsw-alias-label-primary);\n  font-weight: 500;\n  text-align: right;\n}\n\n.dr-itemSnippet {\n  display: -webkit-box;\n  overflow: hidden;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12.5px;\n  line-height: 1.55;\n  overflow-wrap: anywhere;\n  -webkit-box-orient: vertical;\n  -webkit-line-clamp: 2;\n}\n\n.dr-itemMeta {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 5px 6px;\n  min-width: 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.45;\n}\n\n.dr-itemChannel {\n  margin-left: auto;\n  overflow: hidden;\n  color: var(--dsw-alias-label-secondary);\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n\n.dr-badge {\n  display: inline-flex;\n  align-items: center;\n  gap: 4px;\n  height: 22px;\n  padding: 0 7px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 999px;\n  background: var(--dsw-alias-bg-layer-2);\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n  line-height: 1;\n  white-space: nowrap;\n}\n\n.dr-grade {\n  display: inline-flex;\n  flex: none;\n  align-items: center;\n  justify-content: center;\n  width: 22px;\n  height: 22px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 6px;\n  background: var(--dsw-alias-bg-layer-2);\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11px;\n  line-height: 1;\n  font-weight: 600;\n}\n\n.dr-grade--large {\n  width: 30px;\n  height: 30px;\n  border-radius: 8px;\n  font-size: 13px;\n}\n\n.dr-badge--success,\n.dr-grade--success {\n  border-color: color-mix(in srgb, var(--dsw-alias-state-success-primary) 28%, transparent);\n  background: color-mix(in srgb, var(--dsw-alias-state-success-primary) 11%, transparent);\n  color: var(--dsw-alias-state-success-primary);\n}\n\n.dr-badge--warn,\n.dr-grade--warn {\n  border-color: color-mix(in srgb, var(--dsw-alias-state-warn-primary) 28%, transparent);\n  background: color-mix(in srgb, var(--dsw-alias-state-warn-primary) 11%, transparent);\n  color: var(--dsw-alias-state-warn-primary);\n}\n\n.dr-badge--error,\n.dr-grade--error {\n  border-color: color-mix(in srgb, var(--dsw-alias-state-error-primary) 28%, transparent);\n  background: color-mix(in srgb, var(--dsw-alias-state-error-primary) 11%, transparent);\n  color: var(--dsw-alias-state-error-primary);\n}\n\n.dr-badge--brand,\n.dr-grade--brand {\n  border-color: color-mix(in srgb, var(--dsw-alias-brand-primary) 22%, transparent);\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, transparent);\n  color: var(--dsw-alias-brand-primary);\n}\n\n.dr-badge--idle,\n.dr-grade--idle {\n  border-color: color-mix(in srgb, var(--dsw-alias-state-idle-primary) 28%, transparent);\n  background: color-mix(in srgb, var(--dsw-alias-state-idle-primary) 10%, transparent);\n  color: var(--dsw-alias-state-idle-primary);\n}\n\n.dr-empty {\n  display: flex;\n  flex: 1;\n  flex-direction: column;\n  align-items: center;\n  justify-content: center;\n  gap: 7px;\n  min-height: 190px;\n  padding: 30px 20px;\n  color: var(--dsw-alias-label-secondary);\n  text-align: center;\n}\n\n.dr-emptyIcon {\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  width: 46px;\n  height: 46px;\n  margin-bottom: 3px;\n  border-radius: 50%;\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 8%, transparent);\n  color: var(--dsw-alias-brand-primary);\n}\n\n.dr-emptyTitle {\n  margin: 0;\n  color: var(--dsw-alias-label-primary);\n  font-size: 14px;\n  line-height: 1.5;\n  font-weight: 500;\n}\n\n.dr-emptyHint {\n  max-width: 380px;\n  margin: 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12.5px;\n  line-height: 1.65;\n}\n\n.dr-detail {\n  display: flex;\n  flex: 1;\n  min-height: 0;\n  overflow: hidden;\n}\n\n.dr-detailScroll {\n  display: flex;\n  flex: 1;\n  flex-direction: column;\n  gap: 15px;\n  min-width: 0;\n  min-height: 0;\n  overflow: auto;\n  padding: 18px 20px 26px;\n  scrollbar-gutter: stable;\n}\n\n.dr-detailHead {\n  display: flex;\n  align-items: flex-start;\n  gap: 14px;\n  min-width: 0;\n}\n\n.dr-detailTitleWrap {\n  display: flex;\n  flex: 1;\n  flex-direction: column;\n  gap: 7px;\n  min-width: 0;\n}\n\n.dr-badgeRow {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 6px;\n}\n\n.dr-detailTitle {\n  margin: 0;\n  font-size: 18px;\n  line-height: 1.5;\n  font-weight: 600;\n  letter-spacing: -0.01em;\n  overflow-wrap: anywhere;\n}\n\n.dr-metaRow {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 4px 12px;\n  min-width: 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.55;\n}\n\n.dr-metaItem {\n  display: inline-flex;\n  align-items: baseline;\n  gap: 4px;\n  max-width: 100%;\n  min-width: 0;\n}\n\n.dr-metaLabel {\n  flex: none;\n  color: var(--dsw-alias-label-secondary);\n  opacity: 0.82;\n}\n\n.dr-metaValue {\n  max-width: 240px;\n  overflow: hidden;\n  color: var(--dsw-alias-label-secondary);\n  text-overflow: ellipsis;\n  white-space: nowrap;\n}\n\n.dr-openLink {\n  display: inline-flex;\n  align-items: center;\n  gap: 4px;\n  padding: 2px 6px;\n  border-radius: 6px;\n  color: var(--dsw-alias-brand-primary);\n  font-size: 12px;\n  line-height: 1.4;\n  text-decoration: none;\n  white-space: nowrap;\n}\n\n.dr-openLink:hover {\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 9%, transparent);\n  text-decoration: underline;\n}\n\n.dr-scoreBox {\n  display: flex;\n  flex: none;\n  flex-direction: column;\n  align-items: center;\n  gap: 2px;\n  width: 78px;\n  padding: 9px 8px 8px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 12px;\n  background: var(--dsw-alias-bg-layer-2);\n  text-align: center;\n}\n\n.dr-scoreValue {\n  font-size: 27px;\n  line-height: 32px;\n  font-weight: 600;\n  font-variant-numeric: tabular-nums;\n  letter-spacing: -0.02em;\n}\n\n.dr-scoreCaption {\n  color: var(--dsw-alias-label-secondary);\n  font-size: 10.5px;\n  line-height: 1.35;\n}\n\n.dr-follow {\n  display: flex;\n  flex-direction: column;\n  gap: 11px;\n  padding: 13px 14px 14px;\n  border: 1px solid color-mix(in srgb, var(--dsw-alias-brand-primary) 24%, var(--dsw-alias-border-l1));\n  border-radius: 12px;\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 4%, var(--dsw-alias-bg-layer-2));\n}\n\n.dr-followHead {\n  display: flex;\n  align-items: center;\n  gap: 7px;\n}\n\n.dr-followHeadIcon {\n  display: inline-flex;\n  color: var(--dsw-alias-brand-primary);\n}\n\n.dr-followTitle {\n  margin: 0;\n  font-size: 13px;\n  line-height: 1.5;\n  font-weight: 600;\n}\n\n.dr-followTop {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: flex-end;\n  gap: 9px 14px;\n}\n\n.dr-field {\n  display: flex;\n  flex-direction: column;\n  gap: 5px;\n  min-width: 0;\n}\n\n.dr-field--status {\n  flex: 0 1 190px;\n  min-width: 160px;\n}\n\n.dr-field--note {\n  width: 100%;\n}\n\n.dr-label {\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.4;\n}\n\n.dr-help {\n  margin: 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n  line-height: 1.55;\n}\n\n.dr-statusHelp {\n  flex: 1 1 220px;\n  min-width: 180px;\n  padding-bottom: 5px;\n}\n\n.dr-noteHead {\n  display: flex;\n  align-items: center;\n  justify-content: space-between;\n  gap: 10px;\n}\n\n.dr-counter {\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11px;\n  line-height: 1.5;\n  font-variant-numeric: tabular-nums;\n}\n\n.dr-textarea {\n  display: block;\n  width: 100%;\n  min-height: 78px;\n  padding: 9px 10px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 9px;\n  outline: none;\n  background: var(--dsw-alias-bg-base);\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n  line-height: 1.65;\n  resize: vertical;\n}\n\n.dr-textarea::placeholder {\n  color: var(--dsw-alias-label-secondary);\n  opacity: 0.85;\n}\n\n.dr-textarea:hover {\n  border-color: var(--dsw-alias-border-l2);\n}\n\n.dr-textarea:focus {\n  border-color: var(--dsw-alias-brand-primary);\n  box-shadow: 0 0 0 2px color-mix(in srgb, var(--dsw-alias-brand-primary) 16%, transparent);\n}\n\n.dr-textarea:disabled {\n  opacity: 0.6;\n}\n\n.dr-followFooter {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  justify-content: space-between;\n  gap: 9px 12px;\n}\n\n.dr-followFooter .dr-help {\n  flex: 1 1 230px;\n}\n\n.dr-section {\n  display: flex;\n  flex-direction: column;\n  gap: 9px;\n  min-width: 0;\n  padding-top: 14px;\n  border-top: 1px solid var(--dsw-alias-border-l1);\n}\n\n.dr-sectionTitle {\n  display: flex;\n  align-items: center;\n  gap: 7px;\n  margin: 0;\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n  line-height: 1.5;\n  font-weight: 600;\n}\n\n.dr-sectionIcon {\n  display: inline-flex;\n  flex: none;\n  align-items: center;\n  justify-content: center;\n  width: 24px;\n  height: 24px;\n  border-radius: 7px;\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 9%, transparent);\n  color: var(--dsw-alias-brand-primary);\n}\n\n.dr-kv {\n  display: flex;\n  flex-direction: column;\n  gap: 2px;\n  min-width: 0;\n}\n\n.dr-k {\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n  line-height: 1.5;\n}\n\n.dr-v {\n  color: var(--dsw-alias-label-primary);\n  font-size: 13.5px;\n  line-height: 1.65;\n  overflow-wrap: anywhere;\n}\n\n.dr-quote {\n  margin: 0;\n  padding: 10px 12px;\n  border-left: 3px solid var(--dsw-alias-brand-primary);\n  border-radius: 0 8px 8px 0;\n  background: var(--dsw-alias-bg-layer-2);\n  color: var(--dsw-alias-label-primary);\n  font-size: 13.5px;\n  line-height: 1.75;\n  white-space: pre-wrap;\n  overflow-wrap: anywhere;\n}\n\n.dr-muted {\n  margin: 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 13px;\n  line-height: 1.65;\n}\n\n.dr-sectionHint {\n  margin: 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n  line-height: 1.55;\n}\n\n.dr-reasons {\n  display: flex;\n  flex-direction: column;\n  gap: 3px;\n  margin: 0;\n  padding-left: 18px;\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n  line-height: 1.65;\n}\n\n.dr-reasons li::marker {\n  color: var(--dsw-alias-brand-primary);\n}\n\n.dr-signalRow {\n  display: flex;\n  flex-wrap: wrap;\n  gap: 6px;\n}\n\n.dr-signal {\n  display: inline-flex;\n  align-items: center;\n  gap: 5px;\n  height: 24px;\n  padding: 0 7px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 7px;\n  background: var(--dsw-alias-bg-layer-2);\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n  white-space: nowrap;\n}\n\n.dr-signalValue {\n  color: var(--dsw-alias-label-primary);\n  font-weight: 500;\n  font-variant-numeric: tabular-nums;\n}\n\n.dr-signal--negative .dr-signalValue {\n  color: var(--dsw-alias-state-error-primary);\n}\n\n.dr-tagRow {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 5px;\n}\n\n.dr-tag {\n  display: inline-flex;\n  align-items: center;\n  height: 22px;\n  padding: 0 7px;\n  border: 1px solid color-mix(in srgb, var(--dsw-alias-brand-primary) 16%, transparent);\n  border-radius: 6px;\n  background: color-mix(in srgb, var(--dsw-alias-brand-primary) 7%, transparent);\n  color: var(--dsw-alias-label-primary);\n  font-size: 11.5px;\n  white-space: nowrap;\n}\n\n.dr-inlineMeta {\n  display: flex;\n  flex-wrap: wrap;\n  gap: 3px 12px;\n  min-width: 0;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 12px;\n  line-height: 1.55;\n}\n\n.dr-replyGroup {\n  display: flex;\n  flex-direction: column;\n  gap: 4px;\n}\n\n.dr-reply {\n  padding: 10px 12px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 9px;\n  background: var(--dsw-alias-bg-layer-2);\n  color: var(--dsw-alias-label-primary);\n  font-size: 13.5px;\n  line-height: 1.75;\n  white-space: pre-wrap;\n  overflow-wrap: anywhere;\n}\n\n.dr-contactGrid {\n  display: grid;\n  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));\n  gap: 7px;\n}\n\n.dr-contact {\n  display: flex;\n  align-items: baseline;\n  gap: 8px;\n  min-width: 0;\n  padding: 7px 9px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 8px;\n  background: var(--dsw-alias-bg-layer-2);\n}\n\n.dr-contactLabel {\n  flex: none;\n  min-width: 44px;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n}\n\n.dr-contactValue {\n  min-width: 0;\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n  line-height: 1.55;\n  text-decoration: none;\n  overflow-wrap: anywhere;\n}\n\na.dr-contactValue:hover {\n  color: var(--dsw-alias-brand-primary);\n  text-decoration: underline;\n}\n\n.dr-noteRaw {\n  display: flex;\n  flex-direction: column;\n  gap: 2px;\n  padding: 9px 11px;\n  border: 1px solid var(--dsw-alias-border-l1);\n  border-radius: 9px;\n  background: var(--dsw-alias-bg-layer-2);\n}\n\n.dr-noteRow {\n  display: flex;\n  align-items: baseline;\n  gap: 8px;\n  min-width: 0;\n}\n\n.dr-noteRow--timed {\n  margin-top: 6px;\n  padding-top: 6px;\n  border-top: 1px dashed var(--dsw-alias-border-l1);\n}\n\n.dr-noteRow--timed:first-child {\n  margin-top: 0;\n  padding-top: 0;\n  border-top: 0;\n}\n\n.dr-noteTime {\n  display: inline-flex;\n  flex: none;\n  align-items: center;\n  gap: 4px;\n  color: var(--dsw-alias-label-secondary);\n  font-size: 11.5px;\n  line-height: 1.65;\n  font-variant-numeric: tabular-nums;\n  white-space: nowrap;\n}\n\n.dr-noteText {\n  flex: 1;\n  min-width: 0;\n  color: var(--dsw-alias-label-primary);\n  font-size: 13px;\n  line-height: 1.7;\n  white-space: pre-wrap;\n  overflow-wrap: anywhere;\n}\n\n.dr-enrich {\n  display: grid;\n  gap: 5px;\n  padding: 9px 11px;\n  border: 1px dashed var(--dsw-alias-border-l2);\n  border-radius: 8px;\n  background: var(--dsw-alias-bg-layer-2);\n}\n\n.dr-toast {\n  position: fixed;\n  right: 22px;\n  bottom: 22px;\n  z-index: 1000;\n  display: flex;\n  align-items: flex-start;\n  gap: 9px;\n  max-width: min(430px, calc(100vw - 32px));\n  padding: 10px 11px 10px 12px;\n  border: 1px solid var(--dsw-alias-border-l2);\n  border-radius: 11px;\n  background: var(--dsw-alias-bg-overlay);\n  color: var(--dsw-alias-label-primary);\n  box-shadow: 0 14px 36px color-mix(in srgb, var(--dsw-alias-label-primary) 18%, transparent);\n  font-size: 13px;\n  line-height: 1.55;\n}\n\n.dr-toast--error {\n  border-color: color-mix(in srgb, var(--dsw-alias-state-error-primary) 35%, var(--dsw-alias-border-l1));\n}\n\n.dr-toastIcon {\n  display: flex;\n  flex: none;\n  margin-top: 2px;\n  color: var(--dsw-alias-state-success-primary);\n}\n\n.dr-toast--error .dr-toastIcon {\n  color: var(--dsw-alias-state-error-primary);\n}\n\n.dr-toastMessage {\n  flex: 1;\n  min-width: 0;\n  overflow-wrap: anywhere;\n}\n\n.dr-toastClose {\n  display: inline-flex;\n  flex: none;\n  align-items: center;\n  justify-content: center;\n  width: 24px;\n  height: 24px;\n  padding: 0;\n  border: 0;\n  border-radius: 6px;\n  background: transparent;\n  color: var(--dsw-alias-label-secondary);\n  cursor: pointer;\n}\n\n.dr-toastClose:hover {\n  background: color-mix(in srgb, var(--dsw-alias-label-primary) 8%, transparent);\n  color: var(--dsw-alias-label-primary);\n}\n\n.dr-navGlyph {\n  display: block;\n  overflow: visible;\n}\n\n@media (max-width: 900px) {\n  .dr-kpis {\n    grid-template-columns: repeat(2, minmax(0, 1fr));\n  }\n\n  .dr-workspace {\n    grid-template-columns: 1fr;\n    height: auto;\n    min-height: 0;\n  }\n\n  .dr-listCard {\n    height: 460px;\n  }\n\n  .dr-detailCard {\n    height: clamp(540px, 72vh, 760px);\n  }\n}\n\n@media (max-width: 560px) {\n  .dr-content {\n    padding-right: 16px;\n    padding-left: 16px;\n  }\n\n  .dr-acq {\n    padding: 13px;\n  }\n\n  .dr-acqForm {\n    grid-template-columns: 1fr;\n  }\n\n  .dr-acqField--wide {\n    grid-column: auto;\n  }\n\n  .dr-acqStatus {\n    flex-wrap: wrap;\n  }\n\n  .dr-kpis {\n    gap: 8px;\n  }\n\n  .dr-kpi {\n    padding: 10px 12px;\n  }\n\n  .dr-kpiValue {\n    font-size: 24px;\n    line-height: 30px;\n  }\n\n  .dr-detailScroll {\n    padding: 14px 14px 22px;\n  }\n\n  .dr-detailHead {\n    flex-wrap: wrap;\n  }\n\n  .dr-scoreBox {\n    flex-direction: row;\n    align-items: center;\n    justify-content: flex-start;\n    width: 100%;\n    padding: 7px 10px;\n    gap: 8px;\n    text-align: left;\n  }\n\n  .dr-scoreValue {\n    font-size: 24px;\n    line-height: 28px;\n  }\n\n  .dr-contactGrid {\n    grid-template-columns: 1fr;\n  }\n\n  .dr-toast {\n    right: 12px;\n    bottom: 12px;\n  }\n}\n\n@media (prefers-reduced-motion: reduce) {\n  .dr-spinner,\n  .dr-loadingBar::after {\n    animation: none;\n  }\n\n  .dr-loadingBar::after {\n    left: 32%;\n    width: 36%;\n  }\n}\n";

    const zh = {
      'panel.label': '需求雷达',
      'page.title': '需求雷达获客工作台',
      'page.subtitle': '一键获客、查看并跟进线索，直接读写本机真实线索库',
      'acq.title': '一键获客',
      'acq.subtitle': '填写产品画像，DSH 会自动加载 demand-radar、联网搜索，并把线索写回工作台。',
      'acq.usage': '由你在 DSH 中配置的模型和联网搜索执行；画像会发送给这些服务。不会自动发送任何消息。',
      'acq.loading': '正在读取产品画像…',
      'acq.saved': '已保存画像：{product}',
      'acq.savedMeta': '{customer} · {count} 个关键词',
      'acq.edit': '填写 / 修改画像',
      'acq.collapse': '收起画像',
      'acq.start': '开始获客',
      'acq.again': '再跑一轮',
      'acq.starting': '正在启动…',
      'acq.cancel': '取消本轮',
      'acq.cancelling': '正在停止…',
      'acq.profileError': '产品画像读取异常：{message}',
      'acq.status.starting': '正在为本次获客创建会话…',
      'acq.status.running': '正在后台搜索、复核并入库，耗时可能几分钟。你可以继续使用工作台。',
      'acq.status.cancelling': '正在停止本轮获客…',
      'acq.status.completed': '本轮获客已结束，线索列表会自动刷新。',
      'acq.status.completedNew': '本轮获客已结束，新增 {count} 条线索；列表会自动刷新。',
      'acq.status.completedNone': '本轮获客已结束，没有发现新增线索。',
      'acq.status.cancelled': '本轮获客已取消，期间已写入的线索仍会保留。',
      'acq.status.failed': '本轮获客没有正常完成。',
      'acq.status.session': '搜索步骤和最终总结在左侧“未分组”里的会话“{title}”中；若停在等待确认，请在该会话继续。',
      'acq.status.available': '完整步骤和总结在左侧获客会话中查看。',
      'acq.field.productName': '产品 / 服务名称',
      'acq.field.productDesc': '产品说明（功能 + 场景）',
      'acq.field.valueProp': '核心价值 / 差异点',
      'acq.field.customerProfile': '目标客户是谁',
      'acq.field.keywords': '客户会搜的关键词',
      'acq.field.regions': '目标地区',
      'acq.required': '必填',
      'acq.placeholder.productName': '例如：AI 客服机器人',
      'acq.placeholder.productDesc': '一句话说明你卖什么、解决什么问题',
      'acq.placeholder.valueProp': '可选：客户为什么选你',
      'acq.placeholder.customerProfile': '例如：跨境电商独立站卖家、客服团队 1–10 人',
      'acq.placeholder.keywords': '用逗号分隔，例如：AI 客服, 客服自动化, AI customer support',
      'acq.placeholder.regions': '可选：中国大陆, 东南亚',
      'acq.hint.keywords': '用逗号分隔；这些词会用于生成中英文搜索计划。',
      'acq.hint.regions': '可选；多个地区用逗号分隔。',
      'acq.error.required': '请先填写：{fields}',
      'acq.error.run': '获客任务失败：{message}',
      'acq.error.start': '无法启动获客：{message}',
      'acq.error.cancel': '无法取消：{message}',
      'acq.error.refresh': '获客状态读取失败：{message}',
      'source.label': '唯一数据源',
      'sync.loading': '正在读取线索库…',
      'sync.ok': '已同步',
      'sync.stale': '同步中断，自动重试中',
      'sync.retry': '重试',
      'sync.refresh': '刷新',
      'sync.errorTitle': '无法读取线索库',
      'sync.errorHint': '请确认本机真实线索库存在，然后重试。',
      'overview.total': '线索总数',
      'overview.totalHint': '来自本机唯一真实线索库',
      'overview.pending': '待跟进',
      'overview.pendingHint': '新线索 + 复核中',
      'overview.qualified': '语义复核通过',
      'overview.qualifiedHint': '复核结论为建议优先',
      'overview.touched': '已进入跟进',
      'overview.touchedHint': '已触达及之后',
      'filters.title': '统计与筛选',
      'filters.activeCount': '已启用 {count} 个筛选',
      'filters.clear': '清除全部',
      'filters.group.status': '跟进状态',
      'filters.group.grade': '评级',
      'filters.group.verdict': '复核结论',
      'filters.group.score': '分数',
      'filters.group.channel': '渠道',
      'score.band.high': '80–100',
      'score.band.good': '60–79',
      'score.band.mid': '40–59',
      'score.band.low': '0–39',
      'status.new': '新线索',
      'status.reviewing': '复核中',
      'status.contacted': '已触达',
      'status.replied': '已回复',
      'status.qualified': '已确认商机',
      'status.won': '已成交',
      'status.ignored': '已忽略',
      'grade.A': 'A 级',
      'grade.B': 'B 级',
      'grade.C': 'C 级',
      'verdict.unreviewed': '未复核',
      'verdict.qualified': '建议优先',
      'verdict.maybe': '待核实',
      'verdict.reject': '不建议',
      'urgency.high': '高',
      'urgency.medium': '中',
      'urgency.low': '低',
      'urgency.unknown': '未知',
      'channel.v2ex': 'V2EX',
      'channel.ngabbs': 'NGA',
      'channel.douban': '豆瓣',
      'channel.zhihu': '知乎',
      'channel.xiaohongshu': '小红书',
      'channel.web': '全网搜索',
      'channel.linux.do': 'LINUX DO',
      'channel.reddit': 'Reddit',
      'channel.linkedin': 'LinkedIn',
      'channel.bilibili': '哔哩哔哩',
      'channel.tieba': '百度贴吧',
      'channel.weibo': '微博',
      'channel.douyin': '抖音',
      'channel.kuaishou': '快手',
      'channel.boss': 'BOSS直聘',
      'channel.zhilian': '智联招聘',
      'channel.1688': '1688',
      'channel.other': '其他',
      'list.searchPlaceholder': '搜索标题、原文摘要、作者、评分依据、备注…',
      'list.searchLabel': '搜索线索',
      'list.label': '线索列表',
      'list.clearSearch': '清空搜索',
      'list.sortLabel': '排序',
      'sort.recommended': '优先跟进',
      'sort.score': '分数从高到低',
      'sort.updated': '最近更新',
      'sort.seen': '最近入库',
      'list.count': '显示 {shown} / {total} 条',
      'list.emptyTitle': '暂无符合条件的线索',
      'list.emptyHint': '调整搜索或筛选条件后再试。',
      'list.emptyAllTitle': '线索库中没有线索',
      'list.emptyAllHint': '点击上方“开始获客”，或运行 demand-radar 导入线索后，这里会自动出现。',
      'list.clearFilters': '清除搜索与筛选',
      'list.loading': '正在读取线索…',
      'list.itemAria': '查看线索：{title}',
      'detail.emptyTitle': '选择一条线索查看详情',
      'detail.emptyHint': '从左侧列表选择线索，查看原文、评分依据、复核与跟进记录。',
      'detail.openOriginal': '打开原文',
      'detail.source': '来源',
      'detail.author': '作者',
      'detail.published': '发布',
      'detail.updated': '更新',
      'detail.ruleScore': '规则评分',
      'detail.ruleScoreHint': '仅用于排序，不代表已确认商机。',
      'follow.section': '跟进操作',
      'follow.status': '跟进状态',
      'follow.statusHint': '只有本人实际发送后，才可标记为“已触达”。工作台不会发送任何消息。',
      'follow.note': '新增跟进记录 / 备注',
      'follow.notePlaceholder': '记录本次沟通、判断或下一步计划…',
      'follow.noteHint': '保存时会自动在开头加上当前时间，并追加到历史备注；不会覆盖已有内容。',
      'follow.noteCounter': '{count} / 1000',
      'follow.save': '保存跟进',
      'follow.saving': '保存中…',
      'follow.noChanges': '修改状态或填写跟进记录后即可保存。',
      'original.section': '原文',
      'original.title': '原文标题',
      'original.url': '原始链接',
      'original.summary': '原文摘要',
      'original.noSummary': '线索库中没有记录摘要。',
      'original.enrichment': '采集补充',
      'original.pageTitle': '页面标题',
      'original.pageDescription': '页面描述',
      'original.enrichmentNote': '采集说明',
      'original.enrichmentStatus': '采集状态',
      'score.section': '评分依据',
      'score.reasons': '评分理由',
      'score.signals': '信号分项',
      'score.signal.intent': '意向',
      'score.signal.fit': '匹配',
      'score.signal.recency': '时效',
      'score.signal.source': '来源',
      'score.signal.contact': '联系方式',
      'score.signal.penalty': '扣分',
      'score.matchedKeywords': '命中关键词',
      'score.matchedIntent': '命中意向',
      'score.noReasons': '线索库中没有记录评分理由。',
      'review.section': '语义复核',
      'review.verdict': '复核结论',
      'review.urgency': '紧急度',
      'review.reviewer': '复核人',
      'review.reviewedAt': '复核时间',
      'review.noReason': '尚未记录复核理由。',
      'review.unreviewed': '这条线索尚未进行语义复核。',
      'review.independentHint': '复核结论来自语义判断，与跟进状态相互独立。',
      'reply.section': '回复草稿',
      'reply.personal': '个性化复核回复',
      'reply.template': '模板回复草稿',
      'reply.empty': '线索库中还没有回复草稿。',
      'reply.manual': '仅为草稿，工作台不会自动发送。',
      'contacts.section': '公开联系方式',
      'contacts.empty': '线索库中没有公开联系方式。',
      'contacts.note': '仅展示 demand-radar 已记录的公开商务联系方式。',
      'contacts.email': '邮箱',
      'contacts.phone': '电话',
      'contacts.wechat': '微信',
      'contacts.telegram': 'Telegram',
      'contacts.whatsapp': 'WhatsApp',
      'notes.section': '历史备注与跟进记录',
      'notes.empty': '还没有历史备注。保存第一条跟进记录后会显示在这里。',
      'toast.saved': '已保存到本机线索库。',
      'toast.saveFailed': '保存失败：{message}',
      'toast.close': '关闭通知',
      'error.notFound': '找不到真实线索库：{path}',
      'error.invalidFile': '线索库内容不是有效的 leads.json。',
      'error.unreadable': '没有权限读取真实线索库，请检查文件权限后重试。',
      'error.readFailed': '读取真实线索库失败，请稍后重试。',
      'error.leadNotFound': '这条线索已不在线索库中。',
      'error.busy': '线索库正在被频繁更新，请稍后重试。',
      'error.writeFailed': '写入线索库失败，请检查文件权限后重试。',
      'error.invalidResponse': '本机服务返回了无法识别的数据。',
      'error.network': '无法连接本机 DSH 服务，请稍后重试。',
      'error.http': '请求失败（HTTP {status}）。',
      'error.server': '本机服务暂时不可用，请稍后重试。',
      'common.untitled': '未命名线索',
      'common.notRecorded': '未记录',
    };

    const en = {
      'panel.label': 'Demand Radar',
      'page.title': 'Demand Radar workbench',
      'page.subtitle': 'Start acquisition, review leads, and follow up against the real local lead store',
      'acq.title': 'One-click acquisition',
      'acq.subtitle': 'Fill in your product profile. DSH loads demand-radar, searches the web, and writes leads back to this workbench.',
      'acq.usage': 'Runs on the model and web search configured in DSH; the profile is sent to those services. Nothing is sent to prospects automatically.',
      'acq.loading': 'Loading the saved product profile…',
      'acq.saved': 'Saved profile: {product}',
      'acq.savedMeta': '{customer} · {count} keywords',
      'acq.edit': 'Edit profile',
      'acq.collapse': 'Hide profile',
      'acq.start': 'Start acquisition',
      'acq.again': 'Run again',
      'acq.starting': 'Starting…',
      'acq.cancel': 'Cancel run',
      'acq.cancelling': 'Stopping…',
      'acq.profileError': 'Could not read the product profile: {message}',
      'acq.status.starting': 'Creating a session for this acquisition run…',
      'acq.status.running': 'Searching, reviewing, and importing in the background. This can take a few minutes; you can keep using the workbench.',
      'acq.status.cancelling': 'Stopping this acquisition run…',
      'acq.status.completed': 'This run has ended. The lead list refreshes automatically.',
      'acq.status.completedNew': 'This run has ended with {count} new leads; the list refreshes automatically.',
      'acq.status.completedNone': 'This run has ended with no new leads.',
      'acq.status.cancelled': 'This run was cancelled. Leads already written are kept.',
      'acq.status.failed': 'This acquisition run did not finish successfully.',
      'acq.status.session': 'Search steps and the final summary are in the session "{title}" under Ungrouped on the left. If it is waiting for confirmation, continue there.',
      'acq.status.available': 'See the left acquisition session for the full steps and summary.',
      'acq.field.productName': 'Product or service name',
      'acq.field.productDesc': 'Product description (function and use case)',
      'acq.field.valueProp': 'Core value or differentiator',
      'acq.field.customerProfile': 'Who is the target customer?',
      'acq.field.keywords': 'Keywords customers search for',
      'acq.field.regions': 'Target regions',
      'acq.required': 'Required',
      'acq.placeholder.productName': 'e.g. AI customer support bot',
      'acq.placeholder.productDesc': 'One sentence about what you sell and the problem it solves',
      'acq.placeholder.valueProp': 'Optional: why customers choose you',
      'acq.placeholder.customerProfile': 'e.g. cross-border store owners, 1–10 person support teams',
      'acq.placeholder.keywords': 'Comma-separated, e.g. AI support, customer service automation',
      'acq.placeholder.regions': 'Optional: Mainland China, Southeast Asia',
      'acq.hint.keywords': 'Comma-separated; used to generate Chinese and English search plans.',
      'acq.hint.regions': 'Optional; separate multiple regions with commas.',
      'acq.error.required': 'Please fill in: {fields}',
      'acq.error.run': 'Acquisition failed: {message}',
      'acq.error.start': 'Could not start acquisition: {message}',
      'acq.error.cancel': 'Could not cancel: {message}',
      'acq.error.refresh': 'Could not read acquisition status: {message}',
      'source.label': 'Single data source',
      'sync.loading': 'Reading the lead store…',
      'sync.ok': 'Synced',
      'sync.stale': 'Sync paused, retrying',
      'sync.retry': 'Retry',
      'sync.refresh': 'Refresh',
      'sync.errorTitle': 'Could not read the lead store',
      'sync.errorHint': 'Check that the real local lead store exists, then retry.',
      'overview.total': 'Total leads',
      'overview.totalHint': 'From the one real local lead store',
      'overview.pending': 'To follow up',
      'overview.pendingHint': 'New + in review',
      'overview.qualified': 'Review qualified',
      'overview.qualifiedHint': 'Semantic review says prioritize',
      'overview.touched': 'In follow-up',
      'overview.touchedHint': 'Contacted and beyond',
      'filters.title': 'Statistics and filters',
      'filters.activeCount': '{count} filters active',
      'filters.clear': 'Clear all',
      'filters.group.status': 'Follow-up status',
      'filters.group.grade': 'Grade',
      'filters.group.verdict': 'Review verdict',
      'filters.group.score': 'Score',
      'filters.group.channel': 'Channel',
      'score.band.high': '80–100',
      'score.band.good': '60–79',
      'score.band.mid': '40–59',
      'score.band.low': '0–39',
      'status.new': 'New lead',
      'status.reviewing': 'In review',
      'status.contacted': 'Contacted',
      'status.replied': 'Replied',
      'status.qualified': 'Qualified opportunity',
      'status.won': 'Won',
      'status.ignored': 'Ignored',
      'grade.A': 'Grade A',
      'grade.B': 'Grade B',
      'grade.C': 'Grade C',
      'verdict.unreviewed': 'Unreviewed',
      'verdict.qualified': 'Prioritize',
      'verdict.maybe': 'Verify',
      'verdict.reject': 'Do not pursue',
      'urgency.high': 'High',
      'urgency.medium': 'Medium',
      'urgency.low': 'Low',
      'urgency.unknown': 'Unknown',
      'channel.v2ex': 'V2EX',
      'channel.ngabbs': 'NGA',
      'channel.douban': 'Douban',
      'channel.zhihu': 'Zhihu',
      'channel.xiaohongshu': 'Xiaohongshu',
      'channel.web': 'Web search',
      'channel.linux.do': 'LINUX DO',
      'channel.reddit': 'Reddit',
      'channel.linkedin': 'LinkedIn',
      'channel.bilibili': 'Bilibili',
      'channel.tieba': 'Baidu Tieba',
      'channel.weibo': 'Weibo',
      'channel.douyin': 'Douyin',
      'channel.kuaishou': 'Kuaishou',
      'channel.boss': 'BOSS Zhipin',
      'channel.zhilian': 'Zhaopin',
      'channel.1688': '1688',
      'channel.other': 'Other',
      'list.searchPlaceholder': 'Search titles, source text, authors, scoring reasons, notes…',
      'list.searchLabel': 'Search leads',
      'list.label': 'Lead list',
      'list.clearSearch': 'Clear search',
      'list.sortLabel': 'Sort',
      'sort.recommended': 'Prioritize follow-up',
      'sort.score': 'Highest score',
      'sort.updated': 'Recently updated',
      'sort.seen': 'Recently added',
      'list.count': 'Showing {shown} / {total}',
      'list.emptyTitle': 'No leads match these criteria',
      'list.emptyHint': 'Adjust the search or filters and try again.',
      'list.emptyAllTitle': 'No leads yet',
      'list.emptyAllHint': 'Click Start acquisition above, or run the demand-radar workflow; new leads will appear here.',
      'list.clearFilters': 'Clear search and filters',
      'list.loading': 'Reading leads…',
      'list.itemAria': 'View lead: {title}',
      'detail.emptyTitle': 'Select a lead to see its details',
      'detail.emptyHint': 'Choose a lead on the left to view its original post, scoring, review, and follow-up history.',
      'detail.openOriginal': 'Open original',
      'detail.source': 'Source',
      'detail.author': 'Author',
      'detail.published': 'Published',
      'detail.updated': 'Updated',
      'detail.ruleScore': 'Rule score',
      'detail.ruleScoreHint': 'For sorting only; this is not a confirmed opportunity.',
      'follow.section': 'Follow-up',
      'follow.status': 'Follow-up status',
      'follow.statusHint': 'Mark Contacted only after you have actually sent a message. This workbench never sends messages.',
      'follow.note': 'Add a follow-up or note',
      'follow.notePlaceholder': 'Record the conversation, your assessment, or next steps…',
      'follow.noteHint': 'Saving adds the current time at the start and appends the entry to existing notes without overwriting them.',
      'follow.noteCounter': '{count} / 1000',
      'follow.save': 'Save follow-up',
      'follow.saving': 'Saving…',
      'follow.noChanges': 'Change the status or enter a follow-up to enable saving.',
      'original.section': 'Original post',
      'original.title': 'Original title',
      'original.url': 'Original link',
      'original.summary': 'Original summary',
      'original.noSummary': 'No summary is recorded for this lead.',
      'original.enrichment': 'Captured page details',
      'original.pageTitle': 'Page title',
      'original.pageDescription': 'Page description',
      'original.enrichmentNote': 'Collection note',
      'original.enrichmentStatus': 'Collection status',
      'score.section': 'Scoring basis',
      'score.reasons': 'Score reasons',
      'score.signals': 'Point breakdown',
      'score.signal.intent': 'Intent',
      'score.signal.fit': 'Fit',
      'score.signal.recency': 'Recency',
      'score.signal.source': 'Source',
      'score.signal.contact': 'Contact',
      'score.signal.penalty': 'Penalty',
      'score.matchedKeywords': 'Matched keywords',
      'score.matchedIntent': 'Matched intent',
      'score.noReasons': 'No scoring reasons are recorded.',
      'review.section': 'Semantic review',
      'review.verdict': 'Review verdict',
      'review.urgency': 'Urgency',
      'review.reviewer': 'Reviewer',
      'review.reviewedAt': 'Reviewed at',
      'review.noReason': 'No review reason is recorded.',
      'review.unreviewed': 'This lead has not received a semantic review yet.',
      'review.independentHint': 'Review verdicts are independent from the follow-up status.',
      'reply.section': 'Reply drafts',
      'reply.personal': 'Personalized review reply',
      'reply.template': 'Template draft',
      'reply.empty': 'No reply draft is recorded yet.',
      'reply.manual': 'Draft only. This workbench never sends messages.',
      'contacts.section': 'Public contact details',
      'contacts.empty': 'No public contact details are recorded.',
      'contacts.note': 'Only public business contact details already recorded by demand-radar are shown.',
      'contacts.email': 'Email',
      'contacts.phone': 'Phone',
      'contacts.wechat': 'WeChat',
      'contacts.telegram': 'Telegram',
      'contacts.whatsapp': 'WhatsApp',
      'notes.section': 'History notes and follow-ups',
      'notes.empty': 'No history notes yet. The first saved follow-up will appear here.',
      'toast.saved': 'Saved to the local lead store.',
      'toast.saveFailed': 'Save failed: {message}',
      'toast.close': 'Dismiss notification',
      'error.notFound': 'Real lead store not found: {path}',
      'error.invalidFile': 'The lead store is not a valid leads.json file.',
      'error.unreadable': 'Could not read the real lead store. Check file permissions and try again.',
      'error.readFailed': 'Could not read the real lead store. Try again shortly.',
      'error.leadNotFound': 'This lead is no longer in the store.',
      'error.busy': 'The lead store is being updated frequently. Try again shortly.',
      'error.writeFailed': 'Could not write to the lead store. Check file permissions and try again.',
      'error.invalidResponse': 'The local service returned an unrecognized response.',
      'error.network': 'Could not reach the local DSH service. Try again shortly.',
      'error.http': 'Request failed (HTTP {status}).',
      'error.server': 'The local service is temporarily unavailable. Try again shortly.',
      'common.untitled': 'Untitled lead',
      'common.notRecorded': 'Not recorded',
    };

    const STATUS_ORDER = ['new', 'reviewing', 'contacted', 'replied', 'qualified', 'won', 'ignored'];
    const VERDICT_ORDER = ['qualified', 'maybe', 'reject', 'unreviewed'];
    const GRADE_ORDER = ['A', 'B', 'C'];
    const SCORE_BANDS = [
      { id: 'high', min: 80 },
      { id: 'good', min: 60 },
      { id: 'mid', min: 40 },
      { id: 'low', min: 0 },
    ];
    const EMPTY_FILTERS = Object.freeze({
      status: null,
      grade: null,
      verdict: null,
      source: null,
      score: null,
    });
    const ACQ_EMPTY_PROFILE = Object.freeze({
      productName: '',
      productDesc: '',
      valueProp: '',
      customerProfile: '',
      keywords: '',
      regions: '',
    });
    const ACQ_REQUIRED_FIELDS = ['productName', 'productDesc', 'customerProfile', 'keywords'];
    const ACQ_ACTIVE_PHASES = new Set(['starting', 'running', 'cancelling']);
    const ACQ_PHASES = new Set([...ACQ_ACTIVE_PHASES, 'completed', 'failed', 'cancelled']);
    const ACQ_FIELD_LIMITS = Object.freeze({
      productName: 120,
      productDesc: 2000,
      valueProp: 1000,
      customerProfile: 1000,
      keywords: 2000,
      regions: 500,
    });
    const CONTACT_FIELDS = [
      ['emails', 'email'],
      ['phones', 'phone'],
      ['wechat', 'wechat'],
      ['telegram', 'telegram'],
      ['whatsapp', 'whatsapp'],
    ];

    function fallbackT(key, vars) {
      const template = Object.hasOwn(zh, key) ? zh[key] : key;
      if (!vars) return template;
      return template.replace(/\{(\w+)\}/g, (match, name) => (
        Object.hasOwn(vars, name) ? String(vars[name]) : match
      ));
    }

    function isRecord(value) {
      return value !== null && typeof value === 'object' && !Array.isArray(value);
    }

    function text(value) {
      if (typeof value === 'string') return value;
      if (value === null || value === undefined) return '';
      return String(value);
    }

    function labelOr(t, key, fallback) {
      const value = t(key);
      return value === key ? fallback : value;
    }

    function getStatus(lead) {
      return text(lead && lead.status).trim() || 'new';
    }

    function getVerdict(lead) {
      const review = lead && isRecord(lead.review) ? lead.review : null;
      return (review && text(review.verdict).trim()) || 'unreviewed';
    }

    function getGrade(lead) {
      return text(lead && lead.grade).trim() || 'C';
    }

    function getSource(lead) {
      return text(lead && lead.source).trim() || 'web';
    }

    function getScore(lead) {
      const value = Number(lead && lead.score);
      return Number.isFinite(value) ? value : 0;
    }

    function scoreBand(score) {
      for (const band of SCORE_BANDS) {
        if (score >= band.min) return band.id;
      }
      return 'low';
    }

    function statusTone(status) {
      if (status === 'won') return 'success';
      if (status === 'reviewing') return 'warn';
      if (status === 'contacted' || status === 'replied' || status === 'qualified') return 'brand';
      if (status === 'ignored') return 'neutral';
      return 'idle';
    }

    function verdictTone(verdict) {
      if (verdict === 'qualified') return 'success';
      if (verdict === 'maybe') return 'warn';
      if (verdict === 'reject') return 'error';
      return 'idle';
    }

    function gradeTone(grade) {
      if (grade === 'A') return 'success';
      if (grade === 'B') return 'warn';
      if (grade === 'C') return 'idle';
      return 'neutral';
    }

    function channelLabel(t, source) {
      const value = text(source).trim() || 'web';
      const key = `channel.${value.toLowerCase()}`;
      return labelOr(t, key, value);
    }

    function stringList(value) {
      if (!Array.isArray(value)) return [];
      return value
        .filter(item => typeof item === 'string' && item.trim().length > 0)
        .map(item => item.trim());
    }

    function unique(values) {
      const seen = new Set();
      const result = [];
      for (const value of values) {
        if (!seen.has(value)) {
          seen.add(value);
          result.push(value);
        }
      }
      return result;
    }

    function safeHttpUrl(value) {
      const candidate = text(value).trim();
      return /^https?:\/\//i.test(candidate) ? candidate : null;
    }

    function dateValue(value) {
      const parsed = Date.parse(text(value));
      return Number.isFinite(parsed) ? parsed : 0;
    }

    function formatDate(value, mode) {
      if (!value) return '';
      const date = value instanceof Date ? value : new Date(value);
      if (Number.isNaN(date.getTime())) return text(value);
      const options = mode === 'date'
        ? { year: 'numeric', month: '2-digit', day: '2-digit' }
        : mode === 'clock'
          ? { hour: '2-digit', minute: '2-digit', second: '2-digit' }
          : { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' };
      try {
        return new Intl.DateTimeFormat(undefined, options).format(date);
      } catch {
        return date.toLocaleString();
      }
    }

    function sortLeads(leads, sort) {
      return [...leads].sort((left, right) => {
        if (sort === 'recommended') {
          const rejectedLeft = getVerdict(left) === 'reject' ? 1 : 0;
          const rejectedRight = getVerdict(right) === 'reject' ? 1 : 0;
          const inactiveLeft = ['won', 'ignored'].includes(getStatus(left)) ? 1 : 0;
          const inactiveRight = ['won', 'ignored'].includes(getStatus(right)) ? 1 : 0;
          return rejectedLeft - rejectedRight
            || inactiveLeft - inactiveRight
            || getScore(right) - getScore(left)
            || dateValue(right.updated_at) - dateValue(left.updated_at);
        }
        if (sort === 'updated') {
          return dateValue(right.updated_at) - dateValue(left.updated_at) || getScore(right) - getScore(left);
        }
        if (sort === 'seen') {
          return dateValue(right.first_seen_at) - dateValue(left.first_seen_at) || getScore(right) - getScore(left);
        }
        return getScore(right) - getScore(left) || dateValue(right.updated_at) - dateValue(left.updated_at);
      });
    }

    function searchTextForLead(lead, t) {
      const review = isRecord(lead.review) ? lead.review : {};
      const contacts = isRecord(lead.contacts) ? lead.contacts : {};
      const enrichment = isRecord(lead.enrichment) ? lead.enrichment : {};
      const parts = [
        text(lead.id),
        text(lead.title),
        text(lead.snippet),
        text(lead.url),
        text(lead.url_raw),
        text(lead.author),
        text(lead.source),
        channelLabel(t, getSource(lead)),
        text(lead.query),
        text(lead.status),
        labelOr(t, `status.${getStatus(lead)}`, getStatus(lead)),
        labelOr(t, `verdict.${getVerdict(lead)}`, getVerdict(lead)),
        text(review.reason),
        text(review.reply),
        text(review.reviewer),
        text(lead.draft),
        text(lead.notes),
        text(enrichment.page_title),
        text(enrichment.page_description),
        text(enrichment.note),
        ...stringList(lead.queries),
        ...stringList(lead.matched_keywords),
        ...stringList(lead.matched_intent),
        ...stringList(lead.score_reasons),
        ...CONTACT_FIELDS.flatMap(([field]) => stringList(contacts[field])),
      ];
      return parts.filter(Boolean).join('\n').toLowerCase();
    }

    function parseNoteLines(notes) {
      const value = text(notes).replace(/\r\n?/g, '\n').trim();
      if (!value) return [];
      return value.split('\n').map(line => {
        const match = line.match(/^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\]\s?(.*)$/);
        return match
          ? { time: match[1], body: match[2] }
          : { time: null, body: line };
      });
    }

    function contactRows(contacts) {
      if (!isRecord(contacts)) return [];
      const rows = [];
      for (const [field, type] of CONTACT_FIELDS) {
        const seen = new Set();
        for (const value of stringList(contacts[field])) {
          if (seen.has(value)) continue;
          seen.add(value);
          rows.push({ key: `${type}:${value}`, type, value });
        }
      }
      return rows;
    }

    function parseJsonResponse(response) {
      return response.text().then((raw) => {
        let payload = null;
        let parsed = false;
        if (raw) {
          try {
            payload = JSON.parse(raw);
            parsed = true;
          } catch {
            parsed = false;
          }
        }
        if (!response.ok || payload === null || payload.ok === false) {
          const code = parsed && isRecord(payload) && isRecord(payload.error) ? text(payload.error.code) : '';
          const message = parsed && isRecord(payload) && isRecord(payload.error)
            ? text(payload.error.message)
            : '';
          const error = new Error(message || `HTTP ${response.status}`);
          error.name = 'ApiError';
          error.code = code || 'HTTP_ERROR';
          error.status = response.status;
          throw error;
        }
        if (!parsed || !isRecord(payload) || payload.ok !== true) {
          const error = new Error('Invalid response');
          error.name = 'ApiError';
          error.code = 'INVALID_RESPONSE';
          throw error;
        }
        return payload;
      });
    }

    function normalizeSnapshotPayload(payload) {
      if (!isRecord(payload) || !Array.isArray(payload.leads) || typeof payload.revision !== 'string') {
        const error = new Error('Invalid response');
        error.name = 'ApiError';
        error.code = 'INVALID_RESPONSE';
        throw error;
      }
      return {
        leads: payload.leads.filter(lead => isRecord(lead) && typeof lead.id === 'string' && lead.id.length > 0),
        revision: payload.revision,
        file: isRecord(payload.file) && typeof payload.file.path === 'string'
          ? { path: payload.file.path }
          : { path: EXPECTED_FILE },
        dataUpdatedAt: text(payload.dataUpdatedAt) || null,
        generatedAt: text(payload.generatedAt) || null,
      };
    }

    function normalizeAcquisitionProfile(value) {
      const profile = { ...ACQ_EMPTY_PROFILE };
      if (isRecord(value)) {
        for (const key of Object.keys(profile)) {
          if (typeof value[key] === 'string') profile[key] = value[key];
        }
      }
      return profile;
    }

    function normalizeAcquisitionRun(value) {
      if (!isRecord(value) || typeof value.phase !== 'string' || !ACQ_PHASES.has(value.phase)) return null;
      return {
        id: text(value.id),
        phase: value.phase,
        startedAt: text(value.startedAt) || null,
        finishedAt: text(value.finishedAt) || null,
        sessionId: text(value.sessionId) || null,
        sessionTitle: text(value.sessionTitle) || null,
        productName: text(value.productName) || null,
        error: text(value.error) || null,
        newLeadCount: typeof value.newLeadCount === 'number' && Number.isFinite(value.newLeadCount)
          ? value.newLeadCount
          : null,
      };
    }

    function normalizeAcquisitionPayload(payload) {
      if (!isRecord(payload) || !isRecord(payload.profile)) {
        const error = new Error('Invalid response');
        error.name = 'ApiError';
        error.code = 'INVALID_RESPONSE';
        throw error;
      }
      return {
        run: normalizeAcquisitionRun(payload.run),
        profile: normalizeAcquisitionProfile(payload.profile),
        profileError: text(payload.profileError) || null,
      };
    }

    function acquisitionProfileReady(profile) {
      return ACQ_REQUIRED_FIELDS.every(field => typeof profile[field] === 'string' && profile[field].trim().length > 0);
    }

    function acquisitionKeywordCount(value) {
      return text(value).split(/[,，;；\n]+/u).map(item => item.trim()).filter(Boolean).length;
    }

    function missingAcquisitionFields(profile, t) {
      return ACQ_REQUIRED_FIELDS.filter(field => !text(profile[field]).trim()).map(field => t(`acq.field.${field}`));
    }

    function translateError(error, t) {
      const code = error && typeof error === 'object' ? text(error.code) : '';
      switch (code) {
        case 'LEADS_NOT_FOUND':
          return t('error.notFound', { path: EXPECTED_FILE });
        case 'LEADS_INVALID_JSON':
        case 'LEADS_INVALID_DATA':
          return t('error.invalidFile');
        case 'LEADS_UNREADABLE':
          return t('error.unreadable');
        case 'LEADS_READ_FAILED':
          return t('error.readFailed');
        case 'LEAD_NOT_FOUND':
          return t('error.leadNotFound');
        case 'LEADS_BUSY':
          return t('error.busy');
        case 'LEADS_WRITE_FAILED':
          return t('error.writeFailed');
        case 'INVALID_RESPONSE':
          return t('error.invalidResponse');
        case 'HTTP_ERROR':
          return t('error.http', { status: error && error.status ? error.status : '' });
        default:
          break;
      }
      if (error && error.name === 'TypeError') return t('error.network');
      const message = error && typeof error === 'object' ? text(error.message) : '';
      return message || t('error.server');
    }

    function Icon({ name, size = 16 }) {
      const common = {
        width: size,
        height: size,
        viewBox: '0 0 16 16',
        fill: 'none',
        stroke: 'currentColor',
        strokeWidth: 1.5,
        strokeLinecap: 'round',
        strokeLinejoin: 'round',
        'aria-hidden': true,
        focusable: 'false',
      };
      switch (name) {
        case 'search':
          return h('svg', common, h('circle', { cx: 6.8, cy: 6.8, r: 4.4 }), h('path', { d: 'M10.1 10.1 L13.5 13.5' }));
        case 'close':
          return h('svg', common, h('path', { d: 'M4 4 L12 12 M12 4 L4 12' }));
        case 'refresh':
          return h('svg', common, h('path', { d: 'M12.8 5.2 A5.2 5.2 0 1 0 13.2 8.2' }), h('path', { d: 'M12.8 2.4 V5.6 H9.6' }));
        case 'external':
          return h('svg', common, h('path', { d: 'M9 3 H13 V7' }), h('path', { d: 'M13 3 L7 9' }), h('path', { d: 'M12 9.5 V12.5 H3.5 V4 H6.5' }));
        case 'clock':
          return h('svg', common, h('circle', { cx: 8, cy: 8, r: 5.5 }), h('path', { d: 'M8 4.8 V8 L10.2 9.5' }));
        case 'document':
          return h('svg', common, h('path', { d: 'M4 2.5 H9 L12 5.5 V13.5 H4 Z' }), h('path', { d: 'M9 2.5 V5.5 H12' }), h('path', { d: 'M6 8 H10 M6 10.5 H10' }));
        case 'chart':
          return h('svg', common, h('path', { d: 'M2.8 13.2 H13.2' }), h('path', { d: 'M4.2 13.2 V9.5 M7.1 13.2 V6.3 M10 13.2 V8.2 M12.8 13.2 V3.5' }));
        case 'shield':
          return h('svg', common, h('path', { d: 'M8 2 L13 4 V7.5 C13 10.5 10.8 12.6 8 14 C5.2 12.6 3 10.5 3 7.5 V4 Z' }), h('path', { d: 'M5.7 8.2 L7.3 9.8 L10.4 6.5' }));
        case 'reply':
          return h('svg', common, h('path', { d: 'M3 4 H13 V11 H9 L5.5 13.5 V11 H3 Z' }), h('path', { d: 'M5.5 7 H10.5 M5.5 9 H8.8' }));
        case 'contact':
          return h('svg', common, h('circle', { cx: 6.2, cy: 5.4, r: 2.2 }), h('path', { d: 'M2.4 13 C2.6 10.5 4.1 9.2 6.2 9.2 C8.3 9.2 9.8 10.5 10 13' }), h('path', { d: 'M11 6.4 H14 M11 9.4 H14' }));
        case 'note':
          return h('svg', common, h('path', { d: 'M3.4 12.4 L4 9.9 L10.4 3.5 L12.5 5.6 L6.1 12 Z' }), h('path', { d: 'M9.1 4.8 L11.2 6.9 M4 9.9 L6.1 12' }));
        case 'inbox':
          return h('svg', common, h('path', { d: 'M2.5 9 L4.2 3.5 H11.8 L13.5 9 V13 H2.5 Z' }), h('path', { d: 'M2.5 9 H5.5 L6.5 10.5 H9.5 L10.5 9 H13.5' }));
        case 'alert':
          return h('svg', common, h('path', { d: 'M8 2.2 L14.2 13 H1.8 Z' }), h('path', { d: 'M8 6.2 V9.2' }), h('circle', { cx: 8, cy: 11.3, r: 0.75, fill: 'currentColor', stroke: 'none' }));
        case 'check':
          return h('svg', common, h('path', { d: 'M3.2 8.3 L6.5 11.5 L12.8 4.8' }));
        case 'chevron':
          return h('svg', common, h('path', { d: 'M4 6 L8 10 L12 6' }));
        default:
          return null;
      }
    }

    function RadarGlyph({ size = 24 }) {
      return h(
        'svg',
        {
          width: size,
          height: size,
          viewBox: '0 0 24 24',
          fill: 'none',
          'aria-hidden': true,
          focusable: 'false',
          className: 'dr-navGlyph',
        },
        h('path', { d: 'M4 9 A11 11 0 0 1 15 20', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round', opacity: 0.28 }),
        h('path', { d: 'M4 13 A7 7 0 0 1 11 20', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round', opacity: 0.62 }),
        h('path', { d: 'M4 20 L17.5 6.5', stroke: 'currentColor', strokeWidth: 1.9, strokeLinecap: 'round', opacity: 0.92 }),
        h('circle', { cx: 4, cy: 20, r: 1.8, fill: 'currentColor' }),
        h('circle', { cx: 17.5, cy: 6.5, r: 2, fill: 'var(--dsw-alias-state-warn-primary)' }),
      );
    }

    function RadarNavIcon(props) {
      return h(RadarGlyph, { size: props && props.size ? props.size : 16 });
    }

    function Badge({ tone = 'neutral', title, children }) {
      const className = `dr-badge${tone && tone !== 'neutral' ? ` dr-badge--${tone}` : ''}`;
      return h('span', { className, title }, children);
    }

    function GradeBadge({ grade, large = false }) {
      const tone = gradeTone(grade);
      const className = `dr-grade${tone && tone !== 'neutral' ? ` dr-grade--${tone}` : ''}${large ? ' dr-grade--large' : ''}`;
      return h('span', { className }, grade);
    }

    function FacetChip({ label, count, active, onClick }) {
      return h(
        'button',
        {
          type: 'button',
          className: `dr-chip${active ? ' dr-chip--active' : ''}`,
          'aria-pressed': active,
          onClick,
        },
        h('span', null, label),
        h('span', { className: 'dr-chipCount' }, String(count)),
      );
    }

    function FacetGroup({ title, children }) {
      return h(
        'div',
        { className: 'dr-chipGroup', role: 'group', 'aria-label': title },
        h('div', { className: 'dr-chipGroupLabel' }, title),
        h('div', { className: 'dr-chipRow' }, children),
      );
    }

    function KpiCard({ label, value, hint, tone }) {
      return h(
        'div',
        { className: 'dr-kpi' },
        h(
          'div',
          { className: 'dr-kpiLabel' },
          h('span', { className: `dr-kpiDot${tone ? ` dr-kpiDot--${tone}` : ''}` }),
          h('span', null, label),
        ),
        h('div', { className: 'dr-kpiValue' }, String(value)),
        h('div', { className: 'dr-kpiHint', title: hint }, hint),
      );
    }

    function EmptyState({ icon, busy = false, title, hint, children }) {
      return h(
        'div',
        { className: 'dr-empty' },
        busy
          ? h('div', { className: 'dr-emptyIcon' }, h('span', { className: 'dr-spinner', role: 'status', 'aria-label': title }))
          : h('div', { className: 'dr-emptyIcon' }, h(Icon, { name: icon, size: 22 })),
        h('p', { className: 'dr-emptyTitle' }, title),
        hint ? h('p', { className: 'dr-emptyHint' }, hint) : null,
        children || null,
      );
    }

    function Section({ icon, title, children }) {
      return h(
        'section',
        { className: 'dr-section', 'aria-label': title },
        h(
          'h3',
          { className: 'dr-sectionTitle' },
          h('span', { className: 'dr-sectionIcon' }, h(Icon, { name: icon, size: 14 })),
          h('span', null, title),
        ),
        children,
      );
    }

    function LeadListItem({ lead, t, selected, onSelect }) {
      const title = text(lead.title).trim() || t('common.untitled');
      const snippet = text(lead.snippet).trim();
      const status = getStatus(lead);
      const verdict = getVerdict(lead);
      const channel = channelLabel(t, getSource(lead));
      const published = formatDate(lead.published_at, 'date');
      return h(
        'li',
        { className: 'dr-listItem' },
        h(
          'button',
          {
            type: 'button',
            className: `dr-item${selected ? ' dr-item--selected' : ''}`,
            'aria-label': t('list.itemAria', { title }),
            'aria-current': selected ? 'true' : undefined,
            onClick: () => onSelect(lead.id),
          },
          h(
            'span',
            { className: 'dr-itemTop' },
            h('span', { className: 'dr-itemTitle' }, title),
            h(
              'span',
              { className: 'dr-itemScore' },
              h(GradeBadge, { grade: getGrade(lead) }),
              h('span', { className: 'dr-itemScoreValue' }, String(getScore(lead))),
            ),
          ),
          snippet ? h('span', { className: 'dr-itemSnippet' }, snippet) : null,
          h(
            'span',
            { className: 'dr-itemMeta' },
            h(Badge, { tone: statusTone(status) }, labelOr(t, `status.${status}`, status)),
            h(Badge, { tone: verdictTone(verdict) }, labelOr(t, `verdict.${verdict}`, verdict)),
            h('span', { className: 'dr-itemChannel' }, published ? `${channel} · ${published}` : channel),
          ),
        ),
      );
    }

    function ContactValue({ type, value, t }) {
      if (type === 'email') {
        return h('a', { className: 'dr-contactValue', href: `mailto:${value}`, title: value }, value);
      }
      if (type === 'phone') {
        const dial = value.replace(/[^\d+]/g, '');
        if (dial) {
          return h('a', { className: 'dr-contactValue', href: `tel:${dial}`, title: value }, value);
        }
      }
      return h('span', { className: 'dr-contactValue', title: value }, value);
    }

    function LeadDetail({
      lead,
      t,
      statusValue,
      statusOptions,
      noteValue,
      onStatusChange,
      onNoteChange,
      onSave,
      savingThis,
      saveDisabled,
      savingAny,
      hasChanges,
    }) {
      const statusId = useId();
      const statusHelpId = useId();
      const noteId = useId();
      const noteHelpId = useId();
      const counterId = useId();
      const id = lead.id;
      const title = text(lead.title).trim() || t('common.untitled');
      const status = getStatus(lead);
      const verdict = getVerdict(lead);
      const grade = getGrade(lead);
      const score = getScore(lead);
      const review = isRecord(lead.review) ? lead.review : {};
      const enrichment = isRecord(lead.enrichment) ? lead.enrichment : null;
      const contacts = contactRows(lead.contacts);
      const reasons = stringList(lead.score_reasons);
      const matchedKeywords = stringList(lead.matched_keywords);
      const matchedIntent = stringList(lead.matched_intent);
      const noteLines = parseNoteLines(lead.notes);
      const url = safeHttpUrl(lead.url) || safeHttpUrl(lead.url_raw);
      const rawUrl = text(lead.url || lead.url_raw).trim();
      const published = formatDate(lead.published_at, 'date');
      const updated = formatDate(lead.updated_at, 'datetime');
      const snippet = text(lead.snippet).trim();
      const author = text(lead.author).trim();
      const reviewReason = text(review.reason).trim();
      const urgency = text(review.urgency).trim();
      const reviewer = text(review.reviewer).trim();
      const reviewedAt = formatDate(review.reviewed_at, 'datetime');
      const personalizedReply = text(review.reply).trim();
      const templateDraft = text(lead.draft).trim();
      const noteCount = Array.from(noteValue || '').length;
      const enrichmentRows = [];
      if (enrichment) {
        const statusText = text(enrichment.status).trim();
        const noteText = text(enrichment.note).trim();
        const pageTitle = text(enrichment.page_title).trim();
        const pageDescription = text(enrichment.page_description).trim();
        if (statusText) enrichmentRows.push({ key: 'status', label: t('original.enrichmentStatus'), value: statusText });
        if (noteText) enrichmentRows.push({ key: 'note', label: t('original.enrichmentNote'), value: noteText });
        if (pageTitle) enrichmentRows.push({ key: 'pageTitle', label: t('original.pageTitle'), value: pageTitle });
        if (pageDescription) enrichmentRows.push({ key: 'pageDescription', label: t('original.pageDescription'), value: pageDescription });
      }

      const signalDefs = [
        ['intent_points', 'score.signal.intent', false],
        ['fit_points', 'score.signal.fit', false],
        ['recency_points', 'score.signal.recency', false],
        ['source_points', 'score.signal.source', false],
        ['contact_points', 'score.signal.contact', false],
        ['penalty', 'score.signal.penalty', true],
      ];
      const signals = isRecord(lead.signals) ? lead.signals : null;
      const signalBadges = [];
      if (signals) {
        for (const [field, key, isPenalty] of signalDefs) {
          const value = Number(signals[field]);
          if (!Number.isFinite(value)) continue;
          let display = String(value);
          if (isPenalty) {
            display = value > 0 ? `-${value}` : String(value);
          } else if (value > 0) {
            display = `+${value}`;
          }
          const negative = (isPenalty && value !== 0) || value < 0;
          signalBadges.push(
            h(
              'span',
              { key: field, className: `dr-signal${negative ? ' dr-signal--negative' : ''}` },
              h('span', null, t(key)),
              h('span', { className: 'dr-signalValue' }, display),
            ),
          );
        }
      }

      const metaItems = [];
      metaItems.push(h('span', { key: 'source', className: 'dr-metaItem' },
        h('span', { className: 'dr-metaLabel' }, t('detail.source')),
        h('span', { className: 'dr-metaValue' }, channelLabel(t, getSource(lead))),
      ));
      if (author) {
        metaItems.push(h('span', { key: 'author', className: 'dr-metaItem', title: author },
          h('span', { className: 'dr-metaLabel' }, t('detail.author')),
          h('span', { className: 'dr-metaValue' }, author),
        ));
      }
      if (published) {
        metaItems.push(h('span', { key: 'published', className: 'dr-metaItem' },
          h('span', { className: 'dr-metaLabel' }, t('detail.published')),
          h('span', { className: 'dr-metaValue' }, published),
        ));
      }
      if (updated) {
        metaItems.push(h('span', { key: 'updated', className: 'dr-metaItem' },
          h('span', { className: 'dr-metaLabel' }, t('detail.updated')),
          h('span', { className: 'dr-metaValue' }, updated),
        ));
      }

      const replyNodes = [];
      if (personalizedReply) {
        replyNodes.push(h('div', { key: 'personal', className: 'dr-replyGroup' },
          h('div', { className: 'dr-k' }, t('reply.personal')),
          h('div', { className: 'dr-reply' }, personalizedReply),
        ));
      }
      if (templateDraft) {
        replyNodes.push(h('div', { key: 'template', className: 'dr-replyGroup' },
          h('div', { className: 'dr-k' }, t('reply.template')),
          h('div', { className: 'dr-reply' }, templateDraft),
        ));
      }

      const reviewMeta = [];
      if (reviewer) {
        reviewMeta.push(h('span', { key: 'reviewer', className: 'dr-metaItem', title: reviewer },
          h('span', { className: 'dr-metaLabel' }, t('review.reviewer')),
          h('span', { className: 'dr-metaValue' }, reviewer),
        ));
      }
      if (reviewedAt) {
        reviewMeta.push(h('span', { key: 'reviewedAt', className: 'dr-metaItem' },
          h('span', { className: 'dr-metaLabel' }, t('review.reviewedAt')),
          h('span', { className: 'dr-metaValue' }, reviewedAt),
        ));
      }

      const currentStatusLabel = labelOr(t, `status.${status}`, status);
      const selectOptions = statusOptions.map(option => (
        h('option', { key: option.value, value: option.value }, option.label)
      ));

      return h(
        'div',
        { className: 'dr-detail' },
        h(
          'div',
          { className: 'dr-detailScroll' },
          h(
            'div',
            { className: 'dr-detailHead' },
            h(
              'div',
              { className: 'dr-detailTitleWrap' },
              h(
                'div',
                { className: 'dr-badgeRow' },
                h(Badge, { tone: statusTone(status), title: t('follow.status') }, currentStatusLabel),
                h(Badge, { tone: verdictTone(verdict), title: t('review.verdict') }, labelOr(t, `verdict.${verdict}`, verdict)),
              ),
              h('h2', { className: 'dr-detailTitle' }, title),
              h(
                'div',
                { className: 'dr-metaRow' },
                metaItems,
                url
                  ? h('a', {
                      className: 'dr-openLink',
                      href: url,
                      target: '_blank',
                      rel: 'noopener noreferrer',
                    }, h(Icon, { name: 'external', size: 13 }), t('detail.openOriginal'))
                  : null,
              ),
            ),
            h(
              'div',
              { className: 'dr-scoreBox', title: t('detail.ruleScoreHint') },
              h(GradeBadge, { grade, large: true }),
              h('div', { className: 'dr-scoreValue' }, String(score)),
              h('div', { className: 'dr-scoreCaption' }, t('detail.ruleScore')),
            ),
          ),
          h(
            'form',
            {
              className: 'dr-follow',
              onSubmit: (event) => {
                event.preventDefault();
                if (!saveDisabled) onSave();
              },
            },
            h(
              'div',
              { className: 'dr-followHead' },
              h('span', { className: 'dr-followHeadIcon' }, h(Icon, { name: 'note', size: 15 })),
              h('h3', { className: 'dr-followTitle' }, t('follow.section')),
            ),
            h(
              'div',
              { className: 'dr-followTop' },
              h(
                'div',
                { className: 'dr-field dr-field--status' },
                h('label', { className: 'dr-label', htmlFor: statusId }, t('follow.status')),
                h(
                  'div',
                  { className: 'dr-selectWrap' },
                  h(
                    'select',
                    {
                      id: statusId,
                      className: 'dr-select',
                      value: statusValue,
                      disabled: savingThis,
                      'aria-describedby': statusHelpId,
                      onChange: event => onStatusChange(event.target.value),
                    },
                    selectOptions,
                  ),
                  h('span', { className: 'dr-selectArrow' }, h(Icon, { name: 'chevron', size: 14 })),
                ),
              ),
              h('p', { id: statusHelpId, className: 'dr-help dr-statusHelp' }, t('follow.statusHint')),
            ),
            h(
              'div',
              { className: 'dr-field dr-field--note' },
              h(
                'div',
                { className: 'dr-noteHead' },
                h('label', { className: 'dr-label', htmlFor: noteId }, t('follow.note')),
                h('span', { id: counterId, className: 'dr-counter', 'aria-live': 'off' }, t('follow.noteCounter', { count: noteCount })),
              ),
              h('textarea', {
                id: noteId,
                className: 'dr-textarea',
                value: noteValue,
                rows: 3,
                maxLength: NOTE_LIMIT,
                disabled: savingThis,
                placeholder: t('follow.notePlaceholder'),
                'aria-describedby': `${noteHelpId} ${counterId}`,
                onChange: event => onNoteChange(event.target.value),
              }),
              h('p', { id: noteHelpId, className: 'dr-help' }, t('follow.noteHint')),
            ),
            h(
              'div',
              { className: 'dr-followFooter' },
              h('span', { className: 'dr-help' }, hasChanges ? '' : t('follow.noChanges')),
              h(
                'button',
                {
                  type: 'submit',
                  className: 'dr-button dr-button--primary',
                  disabled: saveDisabled,
                  'aria-busy': savingThis ? 'true' : undefined,
                },
                savingThis ? h('span', { className: 'dr-spinner', 'aria-hidden': true }) : null,
                savingThis ? t('follow.saving') : t('follow.save'),
              ),
            ),
          ),
          h(
            Section,
            { icon: 'document', title: t('original.section') },
            h(
              'div',
              { className: 'dr-kv' },
              h('div', { className: 'dr-k' }, t('original.title')),
              h('div', { className: 'dr-v' }, title),
            ),
            h(
              'div',
              { className: 'dr-kv' },
              h('div', { className: 'dr-k' }, t('original.url')),
              h(
                'div',
                { className: 'dr-badgeRow' },
                h('span', { className: 'dr-v', title: rawUrl }, rawUrl || t('common.notRecorded')),
                url
                  ? h('a', {
                      className: 'dr-openLink',
                      href: url,
                      target: '_blank',
                      rel: 'noopener noreferrer',
                    }, h(Icon, { name: 'external', size: 13 }), t('detail.openOriginal'))
                  : null,
              ),
            ),
            h(
              'div',
              { className: 'dr-kv' },
              h('div', { className: 'dr-k' }, t('original.summary')),
              snippet
                ? h('p', { className: 'dr-quote' }, snippet)
                : h('p', { className: 'dr-muted' }, t('original.noSummary')),
            ),
            enrichmentRows.length > 0
              ? h(
                  'div',
                  { className: 'dr-kv' },
                  h('div', { className: 'dr-k' }, t('original.enrichment')),
                  h(
                    'div',
                    { className: 'dr-enrich' },
                    enrichmentRows.map(row => h('div', { key: row.key, className: 'dr-kv' },
                      h('div', { className: 'dr-k' }, row.label),
                      h('div', { className: 'dr-v' }, row.value),
                    )),
                  ),
                )
              : null,
          ),
          h(
            Section,
            { icon: 'chart', title: t('score.section') },
            h('div', { className: 'dr-k' }, t('score.reasons')),
            reasons.length > 0
              ? h('ul', { className: 'dr-reasons' }, reasons.map((reason, index) => (
                  h('li', { key: `${index}:${reason}` }, reason)
                )))
              : h('p', { className: 'dr-muted' }, t('score.noReasons')),
            signalBadges.length > 0
              ? h(
                  Fragment,
                  null,
                  h('div', { className: 'dr-k' }, t('score.signals')),
                  h('div', { className: 'dr-signalRow' }, signalBadges),
                )
              : null,
            matchedKeywords.length > 0
              ? h(
                  Fragment,
                  null,
                  h('div', { className: 'dr-k' }, t('score.matchedKeywords')),
                  h('div', { className: 'dr-tagRow' }, matchedKeywords.map((keyword, index) => (
                    h('span', { key: `${index}:${keyword}`, className: 'dr-tag' }, keyword)
                  ))),
                )
              : null,
            matchedIntent.length > 0
              ? h(
                  Fragment,
                  null,
                  h('div', { className: 'dr-k' }, t('score.matchedIntent')),
                  h('div', { className: 'dr-tagRow' }, matchedIntent.map((intent, index) => (
                    h('span', { key: `${index}:${intent}`, className: 'dr-tag' }, intent)
                  ))),
                )
              : null,
            h('p', { className: 'dr-sectionHint' }, t('detail.ruleScoreHint')),
          ),
          h(
            Section,
            { icon: 'shield', title: t('review.section') },
            h(
              'div',
              { className: 'dr-badgeRow' },
              h(Badge, { tone: verdictTone(verdict) }, labelOr(t, `verdict.${verdict}`, verdict)),
              urgency
                ? h(Badge, { tone: 'neutral' }, `${t('review.urgency')} · ${labelOr(t, `urgency.${urgency}`, urgency)}`)
                : null,
            ),
            reviewMeta.length > 0 ? h('div', { className: 'dr-inlineMeta' }, reviewMeta) : null,
            verdict === 'unreviewed' && !reviewReason
              ? h('p', { className: 'dr-muted' }, t('review.unreviewed'))
              : reviewReason
                ? h('p', { className: 'dr-quote' }, reviewReason)
                : h('p', { className: 'dr-muted' }, t('review.noReason')),
            h('p', { className: 'dr-sectionHint' }, t('review.independentHint')),
          ),
          h(
            Section,
            { icon: 'reply', title: t('reply.section') },
            replyNodes.length > 0
              ? h(Fragment, null, replyNodes, h('p', { className: 'dr-sectionHint' }, t('reply.manual')))
              : h('p', { className: 'dr-muted' }, t('reply.empty')),
          ),
          h(
            Section,
            { icon: 'contact', title: t('contacts.section') },
            contacts.length > 0
              ? h(
                  'div',
                  { className: 'dr-contactGrid' },
                  contacts.map(contact => h(
                    'div',
                    { key: contact.key, className: 'dr-contact' },
                    h('span', { className: 'dr-contactLabel' }, labelOr(t, `contacts.${contact.type}`, contact.type)),
                    h(ContactValue, { type: contact.type, value: contact.value, t }),
                  )),
                )
              : h('p', { className: 'dr-muted' }, t('contacts.empty')),
            h('p', { className: 'dr-sectionHint' }, t('contacts.note')),
          ),
          h(
            Section,
            { icon: 'note', title: t('notes.section') },
            noteLines.length > 0
              ? h(
                  'div',
                  { className: 'dr-noteRaw' },
                  noteLines.map((entry, index) => h(
                    'div',
                    {
                      key: `${index}:${entry.time || 'untimed'}`,
                      className: `dr-noteRow${entry.time ? ' dr-noteRow--timed' : ''}`,
                    },
                    entry.time
                      ? h(
                          'span',
                          { className: 'dr-noteTime' },
                          h(Icon, { name: 'clock', size: 12 }),
                          entry.time,
                        )
                      : null,
                    h('span', { className: 'dr-noteText' }, entry.body || '\u00a0'),
                  )),
                )
              : h('p', { className: 'dr-muted' }, t('notes.empty')),
          ),
        ),
      );
    }

    function AcquisitionPanel({ t }) {
      const [form, setForm] = useState({ ...ACQ_EMPTY_PROFILE });
      const [expanded, setExpanded] = useState(false);
      const [profileLoaded, setProfileLoaded] = useState(false);
      const [acquisition, setAcquisition] = useState({
        loading: true,
        run: null,
        profileError: null,
        error: null,
      });
      const [submitting, setSubmitting] = useState(false);
      const [cancelling, setCancelling] = useState(false);
      const [actionError, setActionError] = useState('');
      const aliveRef = useRef(true);
      const initializedRef = useRef(false);
      const pollingRef = useRef(false);

      const refresh = useCallback(async () => {
        if (pollingRef.current) return;
        pollingRef.current = true;
        try {
          const response = await fetch(ACQUISITION_API_PATH, {
            method: 'GET',
            headers: { Accept: 'application/json' },
            cache: 'no-store',
            credentials: 'same-origin',
          });
          const payload = await parseJsonResponse(response);
          const next = normalizeAcquisitionPayload(payload);
          if (!aliveRef.current) return;
          setAcquisition({ loading: false, run: next.run, profileError: next.profileError, error: null });
          if (!initializedRef.current) {
            initializedRef.current = true;
            setForm(next.profile);
            setExpanded(!acquisitionProfileReady(next.profile));
            setProfileLoaded(true);
          }
        } catch (error) {
          if (!aliveRef.current) return;
          setAcquisition(previous => ({
            ...previous,
            loading: false,
            error: t('acq.error.refresh', { message: translateError(error, t) }),
          }));
        } finally {
          pollingRef.current = false;
        }
      }, [t]);

      useEffect(() => {
        aliveRef.current = true;
        void refresh();
        const tick = () => {
          if (document.visibilityState !== 'hidden') void refresh();
        };
        const interval = window.setInterval(tick, POLL_MS);
        const onVisibility = () => {
          if (document.visibilityState === 'visible') void refresh();
        };
        window.addEventListener('focus', tick);
        document.addEventListener('visibilitychange', onVisibility);
        return () => {
          aliveRef.current = false;
          pollingRef.current = false;
          window.clearInterval(interval);
          window.removeEventListener('focus', tick);
          document.removeEventListener('visibilitychange', onVisibility);
        };
      }, [refresh]);

      const run = acquisition.run;
      const active = Boolean(run && ACQ_ACTIVE_PHASES.has(run.phase));
      const terminal = Boolean(run && !active);
      const savedReady = acquisitionProfileReady(form);
      const keywordCount = acquisitionKeywordCount(form.keywords);
      const busy = submitting || cancelling;
      const startLabel = submitting
        ? t('acq.starting')
        : terminal
          ? t('acq.again')
          : t('acq.start');

      const updateField = useCallback((field, value) => {
        setForm(previous => ({ ...previous, [field]: value }));
        if (actionError) setActionError('');
      }, [actionError]);

      const startRun = useCallback(async () => {
        if (active || submitting || cancelling) return;
        const missing = missingAcquisitionFields(form, t);
        if (missing.length > 0) {
          setExpanded(true);
          setActionError(t('acq.error.required', { fields: missing.join(', ') }));
          return;
        }
        setActionError('');
        setSubmitting(true);
        try {
          const response = await fetch(ACQUISITION_API_PATH, {
            method: 'POST',
            headers: {
              Accept: 'application/json',
              'Content-Type': 'application/json',
            },
            body: JSON.stringify({ action: 'start', profile: form }),
            cache: 'no-store',
            credentials: 'same-origin',
          });
          const payload = await parseJsonResponse(response);
          const next = normalizeAcquisitionPayload(payload);
          if (!aliveRef.current) return;
          setAcquisition({ loading: false, run: next.run, profileError: next.profileError, error: null });
          setExpanded(Boolean(next.run && next.run.phase === 'failed'));
        } catch (error) {
          if (!aliveRef.current) return;
          setActionError(t('acq.error.start', { message: translateError(error, t) }));
          void refresh();
        } finally {
          if (aliveRef.current) setSubmitting(false);
        }
      }, [active, cancelling, form, refresh, submitting, t]);

      const cancelRun = useCallback(async () => {
        if (!active || cancelling) return;
        setActionError('');
        setCancelling(true);
        try {
          const response = await fetch(ACQUISITION_API_PATH, {
            method: 'POST',
            headers: {
              Accept: 'application/json',
              'Content-Type': 'application/json',
            },
            body: JSON.stringify({ action: 'cancel' }),
            cache: 'no-store',
            credentials: 'same-origin',
          });
          const payload = await parseJsonResponse(response);
          const next = normalizeAcquisitionPayload(payload);
          if (!aliveRef.current) return;
          setAcquisition({ loading: false, run: next.run, profileError: next.profileError, error: null });
        } catch (error) {
          if (!aliveRef.current) return;
          setActionError(t('acq.error.cancel', { message: translateError(error, t) }));
          void refresh();
        } finally {
          if (aliveRef.current) setCancelling(false);
        }
      }, [active, cancelling, refresh, t]);

      let statusText = '';
      let statusIcon = 'clock';
      let statusTone = 'muted';
      if (run) {
        if (run.phase === 'starting') {
          statusText = t('acq.status.starting');
          statusTone = 'active';
        } else if (run.phase === 'running') {
          statusText = t('acq.status.running');
          statusTone = 'active';
        } else if (run.phase === 'cancelling') {
          statusText = t('acq.status.cancelling');
          statusTone = 'active';
        } else if (run.phase === 'completed') {
          statusText = run.newLeadCount !== null && run.newLeadCount > 0
            ? t('acq.status.completedNew', { count: run.newLeadCount })
            : run.newLeadCount === 0
              ? t('acq.status.completedNone')
              : t('acq.status.completed');
          statusTone = 'success';
          statusIcon = 'check';
        } else if (run.phase === 'cancelled') {
          statusText = t('acq.status.cancelled');
          statusIcon = 'inbox';
        } else if (run.phase === 'failed') {
          statusText = run.error
            ? t('acq.error.run', { message: run.error })
            : t('acq.status.failed');
          statusTone = 'error';
          statusIcon = 'alert';
        }
      }
      const sessionHint = run && run.sessionId
        ? t('acq.status.session', { title: run.sessionTitle || run.sessionId })
        : '';

      const statusBox = run
        ? h(
            'div',
            {
              className: `dr-acqStatus dr-acqStatus--${statusTone}`,
              role: statusTone === 'error' ? 'alert' : 'status',
              'aria-live': statusTone === 'error' ? 'assertive' : 'polite',
            },
            h(
              'span',
              { className: 'dr-acqStatusIcon', 'aria-hidden': true },
              statusTone === 'active'
                ? h('span', { className: 'dr-spinner' })
                : h(Icon, { name: statusIcon, size: 17 }),
            ),
            h(
              'div',
              { className: 'dr-acqStatusBody' },
              h('p', { className: 'dr-acqStatusText' }, statusText),
              sessionHint ? h('p', { className: 'dr-acqStatusHint' }, sessionHint) : null,
            ),
            active && run.sessionId
              ? h(
                  'button',
                  {
                    type: 'button',
                    className: 'dr-button',
                    disabled: cancelling,
                    onClick: () => { void cancelRun(); },
                  },
                  h(Icon, { name: 'close', size: 13 }),
                  cancelling ? t('acq.cancelling') : t('acq.cancel'),
                )
              : null,
          )
        : null;

      const field = (name, options = {}) => {
        const {
          multiline = false,
          rows = 2,
          wide = false,
          required = false,
          hint = null,
        } = options;
        const inputProps = {
          className: `dr-acqInput${multiline ? ' dr-acqInput--area' : ''}`,
          value: form[name],
          placeholder: t(`acq.placeholder.${name}`),
          maxLength: ACQ_FIELD_LIMITS[name],
          disabled: active || submitting,
          'aria-required': required ? 'true' : undefined,
          onChange: event => updateField(name, event.target.value),
        };
        return h(
          'label',
          { className: `dr-acqField${wide ? ' dr-acqField--wide' : ''}` },
          h(
            'span',
            { className: 'dr-acqLabel' },
            t(`acq.field.${name}`),
            required
              ? h('span', { className: 'dr-acqRequired', title: t('acq.required') }, '*')
              : null,
          ),
          multiline
            ? h('textarea', { ...inputProps, rows })
            : h('input', { ...inputProps, type: 'text' }),
          hint ? h('span', { className: 'dr-acqFieldHint' }, hint) : null,
        );
      };

      const formBody = h(
        'form',
        {
          className: 'dr-acqForm',
          onSubmit: event => {
            event.preventDefault();
            void startRun();
          },
        },
        field('productName', { required: true }),
        field('regions'),
        field('productDesc', { multiline: true, rows: 3, wide: true, required: true }),
        field('valueProp', { multiline: true, rows: 2, wide: true }),
        field('customerProfile', { multiline: true, rows: 2, wide: true, required: true }),
        field('keywords', {
          multiline: true,
          rows: 2,
          wide: true,
          required: true,
          hint: t('acq.hint.keywords'),
        }),
        h(
          'div',
          { className: 'dr-acqFormActions' },
          h(
            'button',
            {
              type: 'submit',
              className: 'dr-button dr-button--primary',
              disabled: active || busy,
            },
            h(Icon, { name: 'search', size: 14 }),
            startLabel,
          ),
          h(
            'button',
            {
              type: 'button',
              className: 'dr-linkButton',
              disabled: active || busy,
              onClick: () => setExpanded(false),
            },
            t('acq.collapse'),
          ),
        ),
      );

      const summary = savedReady
        ? h(
            'div',
            { className: 'dr-acqSummary' },
            h(
              'div',
              { className: 'dr-acqSummaryText' },
              h('p', { className: 'dr-acqSummaryProduct' }, t('acq.saved', { product: form.productName })),
              h(
                'p',
                { className: 'dr-acqSummaryMeta' },
                t('acq.savedMeta', { customer: form.customerProfile, count: keywordCount }),
              ),
            ),
            !active
              ? h(
                  'button',
                  {
                    type: 'button',
                    className: 'dr-button dr-button--primary',
                    disabled: busy,
                    onClick: () => { void startRun(); },
                  },
                  h(Icon, { name: 'search', size: 14 }),
                  startLabel,
                )
              : null,
          )
        : null;

      const canEdit = profileLoaded;
      return h(
        'section',
        { className: 'dr-acq', 'aria-label': t('acq.title') },
        h(
          'div',
          { className: 'dr-acqHead' },
          h(
            'div',
            { className: 'dr-acqIdentity' },
            h('span', { className: 'dr-acqIcon', 'aria-hidden': true }, h(Icon, { name: 'search', size: 18 })),
            h(
              'div',
              { className: 'dr-acqHeading' },
              h('h2', { className: 'dr-acqTitle' }, t('acq.title')),
              h('p', { className: 'dr-acqSubtitle' }, t('acq.subtitle')),
            ),
          ),
          canEdit
            ? h(
                'button',
                {
                  type: 'button',
                  className: 'dr-linkButton',
                  'aria-expanded': expanded,
                  disabled: active || busy,
                  onClick: () => setExpanded(previous => !previous),
                },
                expanded ? t('acq.collapse') : t('acq.edit'),
              )
            : null,
        ),
        acquisition.error
          ? h(
              'div',
              { className: 'dr-acqBanner', role: 'alert' },
              h(Icon, { name: 'alert', size: 14 }),
              h('span', { className: 'dr-acqBannerText' }, acquisition.error),
              h(
                'button',
                { type: 'button', className: 'dr-linkButton', onClick: () => { void refresh(); } },
                t('sync.retry'),
              ),
            )
          : null,
        acquisition.profileError
          ? h(
              'div',
              { className: 'dr-acqBanner', role: 'alert' },
              h(Icon, { name: 'alert', size: 14 }),
              h(
                'span',
                { className: 'dr-acqBannerText' },
                t('acq.profileError', { message: acquisition.profileError }),
              ),
            )
          : null,
        actionError
          ? h(
              'div',
              { className: 'dr-acqBanner', role: 'alert' },
              h(Icon, { name: 'alert', size: 14 }),
              h('span', { className: 'dr-acqBannerText' }, actionError),
            )
          : null,
        statusBox,
        expanded
          ? formBody
          : savedReady
            ? summary
            : !profileLoaded && acquisition.loading
              ? h('p', { className: 'dr-muted dr-acqLoading' }, t('acq.loading'))
              : null,
        h('p', { className: 'dr-acqUsage' }, t('acq.usage')),
      );
    }

    function WorkbenchPage(props) {
      const t = typeof props.t === 'function' ? props.t : fallbackT;
      const [snapshot, setSnapshot] = useState(null);
      const [sync, setSync] = useState({ phase: 'loading', at: null, error: null });
      const [selectedId, setSelectedId] = useState(null);
      const [search, setSearch] = useState('');
      const [filters, setFilters] = useState({ ...EMPTY_FILTERS });
      const [sort, setSort] = useState('recommended');
      const [noteDrafts, setNoteDrafts] = useState({});
      const [statusDrafts, setStatusDrafts] = useState({});
      const [savingId, setSavingId] = useState(null);
      const [toast, setToast] = useState(null);

      const aliveRef = useRef(true);
      const requestSeq = useRef(0);
      const pollingRef = useRef(false);
      const savingRef = useRef(false);

      const refresh = useCallback(async () => {
        if (pollingRef.current) return;
        const seq = requestSeq.current + 1;
        requestSeq.current = seq;
        pollingRef.current = true;
        try {
          const response = await fetch(API_PATH, {
            method: 'GET',
            headers: { Accept: 'application/json' },
            cache: 'no-store',
            credentials: 'same-origin',
          });
          const payload = await parseJsonResponse(response);
          if (!aliveRef.current || seq !== requestSeq.current) return;
          const next = normalizeSnapshotPayload(payload);
          setSnapshot(previous => (previous && previous.revision === next.revision ? previous : next));
          setSync({ phase: 'ok', at: Date.now(), error: null });
        } catch (error) {
          if (!aliveRef.current || seq !== requestSeq.current) return;
          setSync(previous => ({ phase: 'stale', at: previous.at, error: translateError(error, t) }));
        } finally {
          if (seq === requestSeq.current) pollingRef.current = false;
        }
      }, [t]);

      useEffect(() => {
        aliveRef.current = true;
        void refresh();
        const tick = () => {
          if (document.visibilityState !== 'hidden') void refresh();
        };
        const interval = window.setInterval(tick, POLL_MS);
        const onVisibility = () => {
          if (document.visibilityState === 'visible') void refresh();
        };
        window.addEventListener('focus', tick);
        document.addEventListener('visibilitychange', onVisibility);
        return () => {
          aliveRef.current = false;
          requestSeq.current += 1;
          pollingRef.current = false;
          window.clearInterval(interval);
          window.removeEventListener('focus', tick);
          document.removeEventListener('visibilitychange', onVisibility);
        };
      }, [refresh]);

      useEffect(() => {
        if (!toast) return undefined;
        const timer = window.setTimeout(() => setToast(null), toast.tone === 'error' ? 6500 : 3500);
        return () => window.clearTimeout(timer);
      }, [toast]);

      const allLeads = useMemo(() => (
        snapshot
          ? snapshot.leads.filter(lead => isRecord(lead) && typeof lead.id === 'string' && lead.id.length > 0)
          : []
      ), [snapshot]);

      const counts = useMemo(() => {
        const result = {
          status: {},
          grade: {},
          verdict: {},
          source: {},
          score: {},
        };
        for (const lead of allLeads) {
          const status = getStatus(lead);
          const grade = getGrade(lead);
          const verdict = getVerdict(lead);
          const source = getSource(lead);
          const band = scoreBand(getScore(lead));
          result.status[status] = (result.status[status] || 0) + 1;
          result.grade[grade] = (result.grade[grade] || 0) + 1;
          result.verdict[verdict] = (result.verdict[verdict] || 0) + 1;
          result.source[source] = (result.source[source] || 0) + 1;
          result.score[band] = (result.score[band] || 0) + 1;
        }
        return result;
      }, [allLeads]);

      const statusOptions = useMemo(() => unique([
        ...STATUS_ORDER,
        ...allLeads.map(lead => getStatus(lead)),
      ]), [allLeads]);

      const statusFacet = useMemo(() => statusOptions.map(value => ({
        value,
        label: labelOr(t, `status.${value}`, value),
        count: counts.status[value] || 0,
      })), [statusOptions, counts, t]);

      const gradeFacet = useMemo(() => unique([
        ...GRADE_ORDER,
        ...allLeads.map(lead => getGrade(lead)),
      ]).map(value => ({
        value,
        label: labelOr(t, `grade.${value}`, value),
        count: counts.grade[value] || 0,
      })), [allLeads, counts, t]);

      const verdictFacet = useMemo(() => unique([
        ...VERDICT_ORDER,
        ...allLeads.map(lead => getVerdict(lead)),
      ]).map(value => ({
        value,
        label: labelOr(t, `verdict.${value}`, value),
        count: counts.verdict[value] || 0,
      })), [allLeads, counts, t]);

      const sourceFacet = useMemo(() => Object.keys(counts.source)
        .sort((left, right) => (
          counts.source[right] - counts.source[left] ||
          channelLabel(t, left).localeCompare(channelLabel(t, right))
        ))
        .map(value => ({
          value,
          label: channelLabel(t, value),
          count: counts.source[value] || 0,
        })), [counts, t]);

      const scoreFacet = useMemo(() => SCORE_BANDS.map(band => ({
        value: band.id,
        label: t(`score.band.${band.id}`),
        count: counts.score[band.id] || 0,
      })), [counts, t]);

      const searchIndex = useMemo(() => {
        const index = new Map();
        for (const lead of allLeads) {
          index.set(lead.id, searchTextForLead(lead, t));
        }
        return index;
      }, [allLeads, t]);

      const filteredLeads = useMemo(() => {
        const tokens = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
        const filtered = allLeads.filter(lead => {
          if (filters.status && getStatus(lead) !== filters.status) return false;
          if (filters.grade && getGrade(lead) !== filters.grade) return false;
          if (filters.verdict && getVerdict(lead) !== filters.verdict) return false;
          if (filters.source && getSource(lead) !== filters.source) return false;
          if (filters.score && scoreBand(getScore(lead)) !== filters.score) return false;
          if (tokens.length > 0) {
            const haystack = searchIndex.get(lead.id) || '';
            for (const token of tokens) {
              if (!haystack.includes(token)) return false;
            }
          }
          return true;
        });
        return sortLeads(filtered, sort);
      }, [allLeads, filters, search, searchIndex, sort]);

      const selectedLead = useMemo(() => (
        selectedId !== null && snapshot
          ? allLeads.find(lead => lead.id === selectedId) || null
          : null
      ), [allLeads, selectedId, snapshot]);

      useEffect(() => {
        if (!snapshot) return;
        if (selectedId !== null && allLeads.some(lead => lead.id === selectedId)) return;
        const next = filteredLeads.length > 0 ? filteredLeads[0].id : null;
        if (next !== selectedId) setSelectedId(next);
      }, [snapshot, selectedId, allLeads, filteredLeads]);

      useEffect(() => {
        if (!snapshot) return;
        const ids = new Set(allLeads.map(lead => lead.id));
        const prune = (previous) => {
          let changed = false;
          const next = {};
          for (const [id, value] of Object.entries(previous)) {
            if (ids.has(id)) next[id] = value;
            else changed = true;
          }
          return changed ? next : previous;
        };
        setNoteDrafts(prune);
        setStatusDrafts(prune);
      }, [snapshot, allLeads]);

      const activeFilterCount = Object.values(filters).filter(Boolean).length;
      const hasCriteria = search.trim().length > 0 || activeFilterCount > 0;

      const clearAll = useCallback(() => {
        setSearch('');
        setFilters({ ...EMPTY_FILTERS });
      }, []);

      const toggleFilter = useCallback((key, value) => {
        setFilters(previous => ({
          ...previous,
          [key]: previous[key] === value ? null : value,
        }));
      }, []);

      const retry = useCallback(() => {
        setSync(previous => ({ ...previous, phase: previous.at ? 'stale' : 'loading', error: null }));
        void refresh();
      }, [refresh]);

      const selectedStatusValue = selectedLead
        ? (selectedId !== null && Object.hasOwn(statusDrafts, selectedId)
            ? statusDrafts[selectedId]
            : getStatus(selectedLead))
        : '';
      const selectedNoteValue = selectedId !== null && Object.hasOwn(noteDrafts, selectedId)
        ? noteDrafts[selectedId]
        : '';
      const selectedStatusChanged = selectedLead
        ? selectedStatusValue !== getStatus(selectedLead)
        : false;
      const selectedNoteText = selectedNoteValue.trim();
      const hasChanges = Boolean(selectedLead && (selectedStatusChanged || selectedNoteText.length > 0));
      const savingAny = savingId !== null;
      const savingThis = Boolean(selectedLead && savingId === selectedLead.id);
      const saveDisabled = !selectedLead || !hasChanges || savingAny;

      const handleStatusChange = useCallback((value) => {
        if (!selectedLead) return;
        const id = selectedLead.id;
        setStatusDrafts(previous => {
          const next = { ...previous };
          if (value === getStatus(selectedLead)) delete next[id];
          else next[id] = value;
          return next;
        });
      }, [selectedLead]);

      const handleNoteChange = useCallback((value) => {
        if (!selectedLead) return;
        const id = selectedLead.id;
        setNoteDrafts(previous => {
          const next = { ...previous };
          if (value) next[id] = value;
          else delete next[id];
          return next;
        });
      }, [selectedLead]);

      const saveLead = async () => {
        if (!selectedLead || savingRef.current) return;
        const id = selectedLead.id;
        const currentStatus = getStatus(selectedLead);
        const statusValue = Object.hasOwn(statusDrafts, id) ? statusDrafts[id] : currentStatus;
        const noteValue = Object.hasOwn(noteDrafts, id) ? noteDrafts[id] : '';
        const statusChanged = statusValue !== currentStatus;
        const noteText = noteValue.trim();
        if (!statusChanged && !noteText) return;

        const payload = { id };
        if (statusChanged) payload.status = statusValue;
        if (noteText) payload.note = noteValue;

        savingRef.current = true;
        setSavingId(id);
        try {
          const response = await fetch(API_PATH, {
            method: 'POST',
            headers: {
              Accept: 'application/json',
              'Content-Type': 'application/json',
            },
            body: JSON.stringify(payload),
            cache: 'no-store',
            credentials: 'same-origin',
          });
          const body = await parseJsonResponse(response);
          if (!aliveRef.current) return;
          const next = normalizeSnapshotPayload(body);
          requestSeq.current += 1;
          pollingRef.current = false;
          setSnapshot(previous => (previous && previous.revision === next.revision ? previous : next));
          setSync({ phase: 'ok', at: Date.now(), error: null });
          setStatusDrafts(previous => {
            if (!Object.hasOwn(previous, id)) return previous;
            const copy = { ...previous };
            delete copy[id];
            return copy;
          });
          setNoteDrafts(previous => {
            if (!Object.hasOwn(previous, id)) return previous;
            const copy = { ...previous };
            delete copy[id];
            return copy;
          });
          setToast({ tone: 'success', message: t('toast.saved') });
        } catch (error) {
          if (!aliveRef.current) return;
          setToast({
            tone: 'error',
            message: t('toast.saveFailed', { message: translateError(error, t) }),
          });
          if (error && error.code === 'LEAD_NOT_FOUND') void refresh();
        } finally {
          savingRef.current = false;
          if (aliveRef.current) setSavingId(null);
        }
      };

      const statusOptionsForDetail = useMemo(() => unique([
        ...STATUS_ORDER,
        ...(selectedLead ? [getStatus(selectedLead)] : []),
      ]).map(value => ({
        value,
        label: labelOr(t, `status.${value}`, value),
      })), [selectedLead, t]);

      const errorMessage = sync.error || (sync.phase === 'stale' ? t('sync.stale') : '');
      const syncLabel = sync.phase === 'ok'
        ? `${t('sync.ok')} · ${formatDate(new Date(sync.at || Date.now()), 'clock')}`
        : sync.phase === 'loading'
          ? t('sync.loading')
          : t('sync.stale');
      const syncDotClass = sync.phase === 'ok'
        ? ''
        : sync.phase === 'loading'
          ? ' dr-syncDot--loading'
          : ' dr-syncDot--warn';
      const sourcePath = snapshot && snapshot.file ? snapshot.file.path : EXPECTED_FILE;

      const header = h(
        'header',
        { className: 'dr-header' },
        h(
          'div',
          { className: 'dr-identity' },
          h('div', { className: 'dr-logo', 'aria-hidden': true }, h(RadarGlyph, { size: 26 })),
          h(
            'div',
            { className: 'dr-identityText' },
            h('h1', { className: 'dr-title' }, t('page.title')),
            h('p', { className: 'dr-subtitle' }, t('page.subtitle')),
            h(
              'div',
              { className: 'dr-source', title: sourcePath },
              h(Icon, { name: 'document', size: 13 }),
              h('span', { className: 'dr-sourceLabel' }, t('source.label')),
              h('span', { className: 'dr-sourcePath' }, sourcePath),
            ),
          ),
        ),
        h(
          'div',
          { className: 'dr-headerActions' },
          h(
            'span',
            { className: 'dr-sync' },
            h('span', { className: `dr-syncDot${syncDotClass}`, 'aria-hidden': true }),
            h('span', null, syncLabel),
          ),
          h(
            'button',
            {
              type: 'button',
              className: 'dr-button',
              disabled: !snapshot && sync.phase === 'loading',
              onClick: () => { void refresh(); },
            },
            h(Icon, { name: 'refresh', size: 14 }),
            t('sync.refresh'),
          ),
        ),
      );

      const kpis = snapshot
        ? h(
            'div',
            { className: 'dr-kpis' },
            h(KpiCard, { label: t('overview.total'), value: allLeads.length, hint: t('overview.totalHint'), tone: 'neutral' }),
            h(KpiCard, { label: t('overview.pending'), value: allLeads.filter(lead => ['new', 'reviewing'].includes(getStatus(lead))).length, hint: t('overview.pendingHint'), tone: 'warn' }),
            h(KpiCard, { label: t('overview.qualified'), value: allLeads.filter(lead => getVerdict(lead) === 'qualified').length, hint: t('overview.qualifiedHint'), tone: 'success' }),
            h(KpiCard, { label: t('overview.touched'), value: allLeads.filter(lead => ['contacted', 'replied', 'qualified', 'won'].includes(getStatus(lead))).length, hint: t('overview.touchedHint'), tone: 'brand' }),
          )
        : null;

      const filterPanel = snapshot
        ? h(
            'section',
            { className: 'dr-filters', 'aria-label': t('filters.title') },
            h(
              'div',
              { className: 'dr-filtersHead' },
              h(
                'div',
                { className: 'dr-filtersTitleWrap' },
                h('h2', { className: 'dr-filtersTitle' }, t('filters.title')),
                activeFilterCount > 0
                  ? h('span', { className: 'dr-filtersCount' }, t('filters.activeCount', { count: activeFilterCount }))
                  : null,
              ),
              h(
                'button',
                { type: 'button', className: 'dr-linkButton', disabled: !hasCriteria, onClick: clearAll },
                t('filters.clear'),
              ),
            ),
            h(
              'div',
              { className: 'dr-chipGroups' },
              h(
                FacetGroup,
                { title: t('filters.group.status') },
                statusFacet.map(option => h(FacetChip, {
                  key: option.value,
                  label: option.label,
                  count: option.count,
                  active: filters.status === option.value,
                  onClick: () => toggleFilter('status', option.value),
                })),
              ),
              h(
                FacetGroup,
                { title: t('filters.group.grade') },
                gradeFacet.map(option => h(FacetChip, {
                  key: option.value,
                  label: option.label,
                  count: option.count,
                  active: filters.grade === option.value,
                  onClick: () => toggleFilter('grade', option.value),
                })),
              ),
              h(
                FacetGroup,
                { title: t('filters.group.verdict') },
                verdictFacet.map(option => h(FacetChip, {
                  key: option.value,
                  label: option.label,
                  count: option.count,
                  active: filters.verdict === option.value,
                  onClick: () => toggleFilter('verdict', option.value),
                })),
              ),
              h(
                FacetGroup,
                { title: t('filters.group.score') },
                scoreFacet.map(option => h(FacetChip, {
                  key: option.value,
                  label: option.label,
                  count: option.count,
                  active: filters.score === option.value,
                  onClick: () => toggleFilter('score', option.value),
                })),
              ),
              sourceFacet.length > 0
                ? h(
                    FacetGroup,
                    { title: t('filters.group.channel') },
                    sourceFacet.map(option => h(FacetChip, {
                      key: option.value,
                      label: option.label,
                      count: option.count,
                      active: filters.source === option.value,
                      onClick: () => toggleFilter('source', option.value),
                    })),
                  )
                : null,
            ),
          )
        : null;

      const listCard = snapshot
        ? h(
          'section',
            { className: 'dr-card dr-listCard', 'aria-label': t('list.label') },
            h(
              'div',
              { className: 'dr-cardHeader' },
              h(
                'div',
                { className: 'dr-search', role: 'search' },
                h('span', { className: 'dr-searchIcon' }, h(Icon, { name: 'search', size: 15 })),
                h('input', {
                  type: 'text',
                  className: 'dr-input',
                  value: search,
                  placeholder: t('list.searchPlaceholder'),
                  'aria-label': t('list.searchLabel'),
                  onChange: event => setSearch(event.target.value),
                }),
                search
                  ? h(
                      'button',
                      {
                        type: 'button',
                        className: 'dr-searchClear',
                        'aria-label': t('list.clearSearch'),
                        title: t('list.clearSearch'),
                        onClick: () => setSearch(''),
                      },
                      h(Icon, { name: 'close', size: 14 }),
                    )
                  : null,
              ),
              h(
                'div',
                { className: 'dr-listTools' },
                h(
                  'span',
                  { className: 'dr-resultCount', 'aria-live': 'polite' },
                  t('list.count', { shown: filteredLeads.length, total: allLeads.length }),
                ),
                h(
                  'label',
                  { className: 'dr-sort' },
                  h('span', null, t('list.sortLabel')),
                  h(
                    'span',
                    { className: 'dr-selectWrap' },
                    h(
                      'select',
                      {
                        className: 'dr-select dr-select--compact',
                        value: sort,
                        'aria-label': t('list.sortLabel'),
                        onChange: event => setSort(event.target.value),
                      },
                      h('option', { value: 'recommended' }, t('sort.recommended')),
                      h('option', { value: 'score' }, t('sort.score')),
                      h('option', { value: 'updated' }, t('sort.updated')),
                      h('option', { value: 'seen' }, t('sort.seen')),
                    ),
                    h('span', { className: 'dr-selectArrow' }, h(Icon, { name: 'chevron', size: 13 })),
                  ),
                ),
              ),
            ),
            h(
              'div',
              { className: 'dr-listRegion' },
              filteredLeads.length > 0
                ? h(
                    'ul',
                    { className: 'dr-list', 'aria-label': t('list.label') },
                    filteredLeads.map(lead => h(LeadListItem, {
                      key: lead.id,
                      lead,
                      t,
                      selected: lead.id === selectedId,
                      onSelect: setSelectedId,
                    })),
                  )
                : h(
                    EmptyState,
                    {
                      icon: 'search',
                      title: allLeads.length === 0 ? t('list.emptyAllTitle') : t('list.emptyTitle'),
                      hint: allLeads.length === 0 ? t('list.emptyAllHint') : t('list.emptyHint'),
                    },
                    hasCriteria
                      ? h('button', { type: 'button', className: 'dr-button', onClick: clearAll }, t('list.clearFilters'))
                      : null,
                  ),
            ),
          )
        : null;

      const detailCard = snapshot
        ? h(
            'section',
            {
              className: 'dr-card dr-detailCard',
              'aria-label': selectedLead ? titleOfLead(selectedLead, t) : t('detail.emptyTitle'),
            },
            selectedLead
              ? h(LeadDetail, {
                  lead: selectedLead,
                  t,
                  statusValue: selectedStatusValue,
                  statusOptions: statusOptionsForDetail,
                  noteValue: selectedNoteValue,
                  onStatusChange: handleStatusChange,
                  onNoteChange: handleNoteChange,
                  onSave: saveLead,
                  savingThis,
                  saveDisabled,
                  savingAny,
                  hasChanges,
                })
              : h(EmptyState, {
                  icon: 'inbox',
                  title: allLeads.length === 0 ? t('list.emptyAllTitle') : t('detail.emptyTitle'),
                  hint: allLeads.length === 0 ? t('list.emptyAllHint') : t('detail.emptyHint'),
                }),
          )
        : null;

      const workspace = snapshot
        ? h('div', { className: 'dr-workspace' }, listCard, detailCard)
        : null;

      return h(
        Fragment,
        null,
        h('style', null, CSS),
        h(
          'div',
          { className: 'dr-page' },
          h(
            'div',
            { className: 'dr-content' },
            header,
            h(AcquisitionPanel, { t }),
            !snapshot && sync.phase === 'loading'
              ? h(
                  Fragment,
                  null,
                  h('div', { className: 'dr-loadingBar', 'aria-hidden': true }),
                  h(EmptyState, { icon: 'inbox', busy: true, title: t('list.loading') }),
                )
              : null,
            !snapshot && sync.phase === 'stale'
              ? h(
                  'div',
                  { className: 'dr-initialError', role: 'alert' },
                  h('div', { className: 'dr-initialErrorIcon' }, h(Icon, { name: 'alert', size: 22 })),
                  h('p', { className: 'dr-emptyTitle' }, t('sync.errorTitle')),
                  h('p', { className: 'dr-emptyHint' }, errorMessage || t('sync.errorHint')),
                  h(
                    'button',
                    { type: 'button', className: 'dr-button dr-button--primary', onClick: retry },
                    h(Icon, { name: 'refresh', size: 14 }),
                    t('sync.retry'),
                  ),
                )
              : null,
            snapshot && sync.phase === 'stale'
              ? h(
                  'div',
                  { className: 'dr-errorBanner', role: 'alert' },
                  h(Icon, { name: 'alert', size: 15 }),
                  h('div', { className: 'dr-errorBannerText' }, errorMessage || t('sync.stale')),
                  h('button', { type: 'button', className: 'dr-linkButton', onClick: retry }, t('sync.retry')),
                )
              : null,
            snapshot ? h(Fragment, null, kpis, filterPanel, workspace) : null,
          ),
          toast
            ? h(
                'div',
                {
                  className: `dr-toast${toast.tone === 'error' ? ' dr-toast--error' : ''}`,
                  role: toast.tone === 'error' ? 'alert' : 'status',
                  'aria-live': toast.tone === 'error' ? 'assertive' : 'polite',
                },
                h('span', { className: 'dr-toastIcon' }, h(Icon, { name: toast.tone === 'error' ? 'alert' : 'check', size: 16 })),
                h('span', { className: 'dr-toastMessage' }, toast.message),
                h(
                  'button',
                  {
                    type: 'button',
                    className: 'dr-toastClose',
                    'aria-label': t('toast.close'),
                    title: t('toast.close'),
                    onClick: () => setToast(null),
                  },
                  h(Icon, { name: 'close', size: 14 }),
                ),
              )
            : null,
        ),
      );
    }

    function titleOfLead(lead, t) {
      const title = text(lead && lead.title).trim();
      return title || t('common.untitled');
    }

    return {
      inject: ['slots', 'layout', 'locale'],
      apply(ctx) {
        ctx.effect(
          () => ctx.locale.register(NS, { zh, en }),
          'demand radar workbench: locale dictionaries',
        );
        const t = ctx.locale.bind(NS);
        const layout = ctx.layout;

        ctx.effect(
          () => () => {
            try {
              const info = layout.panelInfo.getSnapshot();
              if (info && info.activePanelId === PANEL_ID) layout.selectPanel(null);
            } catch {
              // The layout may already have restored its own selection.
            }
          },
          'demand radar workbench: release owned main panel',
        );

        ctx.slots.inject('main', () => ctx.slots.register({
          name: 'main',
          key: PANEL_ID,
          locale: NS,
        }, WorkbenchPage));

        ctx.slots.inject('sidebar.panellist', () => ctx.slots.register({
          name: 'sidebar.panellist',
          id: PANEL_ID,
          order: 20,
          locale: NS,
          label: () => t('panel.label'),
        }, RadarNavIcon));
      },
    };
  },
});
