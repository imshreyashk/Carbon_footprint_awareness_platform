from setuptools import setup, find_packages

setup(
    name="carbon-footprint-platform",
    version="1.0.0",
    author="Carbon Tracker Team",
    description="Enterprise-grade carbon emission tracking engine",
    packages=find_packages(),
    install_requires=[
        "streamlit",
        "pandas",
        "requests",
    ],
    python_requires=">=3.9",
)
