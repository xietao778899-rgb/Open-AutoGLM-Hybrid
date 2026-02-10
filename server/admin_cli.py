"""
AutoGLM API Server - 管理员 CLI 工具
用于注册设备、查看状态等管理操作
"""

import argparse
import json
import sys

import requests


def main():
    parser = argparse.ArgumentParser(
        description="AutoGLM API Server 管理工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 注册新设备
  python admin_cli.py register --name "我的手机" --server http://localhost:9000 --admin-token your_admin_token
  
  # 列出所有设备
  python admin_cli.py list-devices --server http://localhost:9000 --admin-token your_admin_token
  
  # 查看服务端状态
  python admin_cli.py status --server http://localhost:9000
  
  # 查看 API 使用统计
  python admin_cli.py usage --server http://localhost:9000 --admin-token your_admin_token
        """
    )

    parser.add_argument("--server", default="http://localhost:9000", help="服务端地址")
    parser.add_argument("--admin-token", default="", help="管理员令牌")

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # 注册设备
    reg_parser = subparsers.add_parser("register", help="注册新设备")
    reg_parser.add_argument("--name", required=True, help="设备名称")
    reg_parser.add_argument("--platform", default="android", help="设备平台 (默认: android)")

    # 列出设备
    subparsers.add_parser("list-devices", help="列出所有设备")

    # 删除设备
    del_parser = subparsers.add_parser("delete-device", help="删除设备")
    del_parser.add_argument("--id", required=True, help="设备 ID")

    # 服务端状态
    subparsers.add_parser("status", help="查看服务端状态")

    # 使用统计
    subparsers.add_parser("usage", help="查看 API 使用统计")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    server = args.server.rstrip("/")
    admin_headers = {
        "Authorization": f"Bearer {args.admin_token}",
        "Content-Type": "application/json",
    }

    try:
        if args.command == "status":
            resp = requests.get(f"{server}/health", timeout=5)
            data = resp.json()
            print("\n===== 服务端状态 =====")
            print(f"  状态: {data.get('status', 'unknown')}")
            print(f"  AI API 已配置: {data.get('ai_api_configured', False)}")
            if data.get("ai_api_configured"):
                print(f"  API 地址: {data.get('ai_api_base_url', 'N/A')}")
                print(f"  默认模型: {data.get('default_model', 'N/A')}")
            print()

        elif args.command == "register":
            if not args.admin_token:
                print("[ERROR] 需要管理员令牌 (--admin-token)")
                sys.exit(1)

            resp = requests.post(
                f"{server}/api/v1/devices/register",
                headers=admin_headers,
                json={"name": args.name, "platform": args.platform},
                timeout=10
            )

            if resp.status_code == 200:
                data = resp.json()
                print("\n===== 设备注册成功 =====")
                print(f"  设备名称: {data['name']}")
                print(f"  设备 ID: {data['id']}")
                print(f"  设备令牌: {data['device_token']}")
                print()
                print("  ⚠️  请妥善保管设备令牌，它只会显示一次！")
                print()
                print("  在 Termux 部署时使用此令牌配置服务端模式：")
                print(f"    服务端地址: {server}")
                print(f"    设备令牌: {data['device_token']}")
                print()
            else:
                print(f"[ERROR] 注册失败: {resp.status_code} - {resp.text}")

        elif args.command == "list-devices":
            if not args.admin_token:
                print("[ERROR] 需要管理员令牌 (--admin-token)")
                sys.exit(1)

            resp = requests.get(
                f"{server}/api/v1/devices/",
                headers=admin_headers,
                timeout=10
            )

            if resp.status_code == 200:
                devices = resp.json()
                print(f"\n===== 已注册设备 ({len(devices)} 台) =====")
                for d in devices:
                    import datetime
                    created = datetime.datetime.fromtimestamp(d["created_at"]).strftime("%Y-%m-%d %H:%M")
                    status_icon = "🟢" if d["status"] == "online" else "⚪"
                    print(f"  {status_icon} {d['name']} (ID: {d['id'][:8]}...)")
                    print(f"     平台: {d['platform']} | 状态: {d['status']} | 注册: {created}")
                print()
            else:
                print(f"[ERROR] 查询失败: {resp.status_code} - {resp.text}")

        elif args.command == "delete-device":
            if not args.admin_token:
                print("[ERROR] 需要管理员令牌 (--admin-token)")
                sys.exit(1)

            resp = requests.delete(
                f"{server}/api/v1/devices/{args.id}",
                headers=admin_headers,
                timeout=10
            )

            if resp.status_code == 200:
                print(f"[SUCCESS] 设备已删除: {args.id}")
            else:
                print(f"[ERROR] 删除失败: {resp.status_code} - {resp.text}")

        elif args.command == "usage":
            # 查看所有设备的使用统计（需要管理员令牌通过健康检查间接验证）
            resp = requests.get(f"{server}/health", timeout=5)
            if resp.status_code == 200:
                print("\n===== 服务端信息 =====")
                data = resp.json()
                print(json.dumps(data, indent=2, ensure_ascii=False))
                print()

    except requests.ConnectionError:
        print(f"[ERROR] 无法连接到服务端: {server}")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
