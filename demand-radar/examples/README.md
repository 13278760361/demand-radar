# 示例数据

- `import-example.json` 是给「AI 客服机器人」示例画像准备的三条**合成数据**：两条需求信号、一条目标公司。域名均使用保留示例域，联系方式为 `.invalid` 占位地址，不对应任何真实个人或公司。
- 先 `init --example`（或提供你自己的画像），然后可执行 `import --file examples/import-example.json --json` 体验入库、评分、复核和报告。示例发布时间是固定的 2026-12-18 前后，日后导入时“新近度”分会自然降低。
- 真实采集时从 `templates/search-results.template.json` 复制空模板，填写宿主搜索工具真实返回的字段；不要把尖括号占位符原样导入。
