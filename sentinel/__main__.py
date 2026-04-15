"""
CLI entry point for AI Code Sentinel.
"""

import argparse
import uvicorn


def main():
    parser = argparse.ArgumentParser(description="AI Code Sentinel")
    subparsers = parser.add_subparsers(dest="command")

    # Serve command
    serve_parser = subparsers.add_parser("serve", help="Start the webhook server")
    serve_parser.add_argument("--host", default="0.0.0.0", help="Host to bind")
    serve_parser.add_argument("--port", type=int, default=8080, help="Port to bind")
    serve_parser.add_argument("--reload", action="store_true", help="Enable auto-reload")

    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Show token usage statistics")

    args = parser.parse_args()

    if args.command == "serve":
        uvicorn.run(
            "sentinel.server:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
        )
    elif args.command == "stats":
        from sentinel.token_tracker import TokenTracker
        tracker = TokenTracker()
        daily = tracker.get_daily_usage()
        monthly = tracker.get_monthly_usage()

        print("=== Token Usage Statistics ===")
        print(f"\nToday:")
        print(f"  Reviews: {daily['reviews_count']}")
        print(f"  Tokens:  {daily['total_tokens']:,}")
        print(f"  Cost:    ${daily['total_cost']:.4f}")

        print(f"\nLast 30 days:")
        print(f"  Reviews: {monthly['reviews_count']}")
        print(f"  Tokens:  {monthly['total_tokens']:,}")
        print(f"  Cost:    ${monthly['total_cost']:.4f}")

        if monthly["by_agent"]:
            print(f"\nBy Agent:")
            for agent, data in monthly["by_agent"].items():
                print(f"  {agent}: {data['tokens']:,} tokens "
                      f"({data['count']} reviews, ${data['cost']:.4f})")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
