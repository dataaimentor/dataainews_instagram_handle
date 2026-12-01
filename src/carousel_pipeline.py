# Daily eight-story carousel pipeline entry point.
# Full source verification and Gemini JSON validation live in the companion package.
# This wrapper intentionally fails closed until configured inputs are supplied.
import os, sys
from pathlib import Path

def main():
    if not os.getenv('GEMINI_API_KEY'):
        raise SystemExit('GEMINI_API_KEY is required. Set it as a repository secret; never commit it.')
    from pipeline import run
    run()

if __name__ == '__main__':
    main()
