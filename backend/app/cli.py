"""合润后端安全运维命令行入口。"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import sys

from app.bootstrap import create_initial_admin, seed_default_rbac
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import DatabaseManager


def _build_parser() -> argparse.ArgumentParser:
    """构建不在进程参数中暴露密码的命令行解析器。"""
    parser = argparse.ArgumentParser(description="合润投研后端管理工具")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("seed-rbac", help="幂等同步默认角色和权限")

    admin_parser = subparsers.add_parser("create-admin", help="创建首个内部管理员")
    admin_parser.add_argument("--username", required=True, help="管理员登录名")
    admin_parser.add_argument("--full-name", default=None, help="管理员姓名")
    admin_parser.add_argument(
        "--password-stdin",
        action="store_true",
        help="从标准输入读取密码，适合密钥管理系统",
    )
    return parser


async def _run(args: argparse.Namespace) -> None:
    """在单独数据库会话中执行所选运维操作。"""
    settings = get_settings()
    database = DatabaseManager(settings)
    try:
        async with database.session_factory() as session:
            if args.command == "seed-rbac":
                await seed_default_rbac(session)
                print("默认角色与权限已同步")
                return

            password = (
                sys.stdin.readline().rstrip("\n")
                if args.password_stdin
                else getpass.getpass("请输入初始管理员密码: ")
            )
            user = await create_initial_admin(
                session,
                settings=settings,
                username=args.username,
                password=password,
                full_name=args.full_name,
            )
            print(f"管理员 {user.username} 已创建")
    finally:
        await database.dispose()


def main() -> None:
    """解析参数、执行命令并输出可读错误。"""
    args = _build_parser().parse_args()
    try:
        asyncio.run(_run(args))
    except AppError as error:
        print(f"操作失败 [{error.code}]: {error.message}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
