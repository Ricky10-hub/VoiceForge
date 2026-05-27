"""VoiceForge — Package setup for pip installation."""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

with open("requirements.txt", "r", encoding="utf-8") as f:
    requirements = [
        line.strip()
        for line in f
        if line.strip() and not line.startswith("#")
    ]

setup(
    name="voiceforge",
    version="1.0.0",
    author="VoiceForge Team",
    description="Real-Time Speech-to-Text & Text-to-Speech Platform",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/voiceforge/voiceforge",
    packages=find_packages(),
    include_package_data=True,
    package_data={
        "voiceforge": [
            "web/**/*",
            "web/css/*",
            "web/js/*",
            "web/assets/*",
        ],
    },
    python_requires=">=3.9",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "voiceforge=voiceforge.cli.main:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Multimedia :: Sound/Audio :: Speech",
    ],
)
