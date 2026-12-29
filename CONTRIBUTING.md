# 贡献指南

感谢你对「智能家庭影院」项目的关注！本指南帮助你快速参与项目开发与改进。

> ⚠️ **本项目仅供个人学习与研究使用，严禁用于任何商业用途。** 提交贡献即表示你同意遵守此项约束。

---

## 如何参与

- 提交 Issue：报告 bug、提出功能建议、询问使用问题。
- 提交 Pull Request：修复 bug、新增功能、改进文档、补充测试。
- 完善文档：README、测试文档、配置说明等。

---

## 开发环境

1. Fork 本仓库并克隆到本地。
2. 安装依赖：

```bash
pip install -r requirements.txt
```

3. 复制环境变量示例：

```bash
cp .env.example .env
```

4. 准备数据：

```bash
make analyze
```

5. 运行测试，确保全部通过：

```bash
make check
```

---

## 代码规范

- Python 版本目标：3.10+
- 格式化与 lint：ruff（配置见 `pyproject.toml`）
- 行长度：100 字符
- 引号：双引号
- 标识符：英文；业务注释：中文
- 提交前务必运行 `make check`

---

## 提交信息格式

建议使用语义化提交信息：

```
<type>(<scope>): <subject>

<body>
```

常见 type：

- `feat`：新功能
- `fix`：修复 bug
- `docs`：文档变更
- `test`：补充/修改测试
- `refactor`：重构
- `perf`：性能优化
- `chore`：构建/工具变更

示例：

```
feat(movies): 新增按语言筛选电影
fix(tvfs): 修复 TVBox 解析空指针异常
docs(readme): 补充部署说明
test(routes): 新增用户状态路由测试
```

---

## Pull Request 流程

1. 从 `main` 分支创建新分支：`git checkout -b feature/your-feature`。
2. 在新分支上进行修改，保持提交历史清晰。
3. 确保 `make check` 通过。
4. 推送分支并创建 Pull Request。
5. 在 PR 描述中说明改动内容、关联的 Issue、测试方式。

---

## 注意事项

- 不要提交敏感信息（API Key、Cookie、Token）到仓库。
- 不要提交大文件或临时文件，必要时更新 `.gitignore`。
- 修改现有接口时，请同步更新相关测试与文档。
- 新增功能请尽量补充单元测试或集成测试。

---

## 问题反馈

遇到问题请在 GitHub Issues 中反馈，并提供：

- 操作系统与 Python 版本
- 复现步骤
- 错误日志或截图
- 期望行为与实际行为
