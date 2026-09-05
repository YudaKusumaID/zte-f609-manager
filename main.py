from cli.app import ZteCLI


def main() -> int:
    """Run the interactive command-line application."""
    try:
        ZteCLI().run()
        return 0
    except KeyboardInterrupt:
        print("\nStopped by user.")
        return 0
    except Exception as error:
        print(f"\nFatal error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
