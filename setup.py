from setuptools import setup, find_packages

setup(
    name="devml",
    version="0.1.0",
    description="Developer-first ML experiment tracking",
    author="Chaitanya Agarwal",  # Change this to your name
    author_email="Chaitanya7141@gmail.com",  # Change this to your email
    packages=find_packages(),
    install_requires=[
        "click>=8.0.0",
        "pandas>=1.3.0",
        "numpy>=1.21.0",
        "matplotlib>=3.4.0",
        "gitpython>=3.1.0",
        "flask>=2.0.0",
        "tabulate>=0.8.0",
        "plotly>=5.0.0",
        "jinja2>=3.0.0",
    ],
    entry_points={
        "console_scripts": [
            "devml=devml.cli.main:cli",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.8+",
    ],
    python_requires=">=3.8",
)