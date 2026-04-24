from setuptools import setup, find_packages

setup(
    name="docklint",
    version="1.0.0",
    description="Линтер Dockerfile с проверками безопасности",
    packages=find_packages(),
    python_requires=">=3.8",
    entry_points={
        "console_scripts": [
            "docklint=docklint.cli:main",
        ],
    },
)
