#!/usr/bin/env python3
from pathlib import Path
from setuptools import setup, find_namespace_packages

ROOT = Path(__file__).parent

setup(
    name="cli-anything-firstrade",
    version="1.0.0",
    author="CLI Anything Contributors",
    description="CLI harness for Firstrade brokerage via bb-browser",
    license="MIT",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    python_requires=">=3.10",
    install_requires=[
        "click>=8.1,<9.0",
        "prompt-toolkit>=3.0,<4.0",
    ],
    extras_require={
        "dev": ["pytest>=7", "pytest-cov>=4"],
    },
    entry_points={
        "console_scripts": [
            "cli-anything-firstrade=cli_anything.firstrade.firstrade_cli:main",
            "firstrade=cli_anything.firstrade.firstrade_cli:main",
        ],
    },
    package_data={
        "cli_anything.firstrade": ["skills/*.md"],
    },
    include_package_data=True,
    zip_safe=False,
)
