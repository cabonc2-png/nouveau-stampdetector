"""
Setup script for StampDetector NG
"""
from setuptools import setup, find_packages
from pathlib import Path

# Lire le README
readme_file = Path(__file__).parent / "README.md"
long_description = readme_file.read_text(encoding='utf-8') if readme_file.exists() else ""

# Lire les requirements
requirements_file = Path(__file__).parent / "requirements.txt"
with open(requirements_file, 'r', encoding='utf-8') as f:
    requirements = [
        line.strip()
        for line in f
        if line.strip() and not line.startswith('#')
    ]

setup(
    name="stampdetector-ng",
    version="1.0.0",
    author="StampDetector Team",
    author_email="contact@stampdetector.com",
    description="Application professionnelle pour scanner et extraire automatiquement les timbres",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/stampdetector/stampdetector-ng",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    include_package_data=True,
    package_data={
        "": [
            "resources/styles/*.qss",
            "resources/icons/*.png",
            "resources/icons/*.ico",
        ]
    },
    install_requires=requirements,
    extras_require={
        'dev': [
            'pytest>=7.4.0',
            'pytest-qt>=4.2.0',
            'black>=23.0.0',
            'flake8>=6.0.0',
        ],
        'cloud-ocr': [
            'google-cloud-vision>=3.4.0',
            'azure-cognitiveservices-vision-computervision>=0.9.0',
        ]
    },
    entry_points={
        'console_scripts': [
            'stampdetector=src.main:main',
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: End Users/Desktop",
        "Topic :: Multimedia :: Graphics :: Capture :: Scanners",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Operating System :: Microsoft :: Windows",
        "Operating System :: Microsoft :: Windows :: Windows 10",
        "Operating System :: Microsoft :: Windows :: Windows 11",
    ],
    python_requires=">=3.9",
    keywords="stamps scanner ocr philately image-processing",
)
