"""Точка входа: python run.py"""
import asyncio
import os
import sys
from pathlib import Path

project_dir = Path(__file__).resolve().parent
os.chdir(project_dir)
sys.path.insert(0, str(project_dir / "src"))

from career_assistant.main import main  # noqa: E402

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
