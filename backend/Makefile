.PHONY: install dev migrate test lint format-check typecheck security migration-check verify compose-config

install: ## 安装锁定的开发依赖
	uv sync --python 3.12 --all-groups

dev: ## 启动本地热更新服务
	uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

migrate: ## 升级数据库到最新版本
	uv run alembic upgrade head

test: ## 运行测试和分支覆盖率
	uv run pytest --cov=app --cov-report=term-missing

lint: ## 检查代码规范
	uv run ruff check app tests

format-check: ## 检查格式但不修改文件
	uv run ruff format --check app tests

typecheck: ## 执行严格静态类型检查
	uv run mypy app tests

security: ## 扫描生产代码安全问题
	uv run bandit -q -r app

migration-check: ## 确认ORM与迁移版本一致
	uv run alembic check

verify: lint format-check typecheck security test migration-check ## 执行交付前全部检查

compose-config: ## 校验Docker Compose配置
	docker compose config --quiet
