# Contribute to DBISAM Helper

Thank you for your interest in contributing to DBISAM Helper! 

## Local Development Setup

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/your-username/dbisamhelper.git
   cd dbisamhelper
   ```
3. Create a virtual environment and install the development dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install -e .[dev]
   ```
4. Set up pre-commit hooks so your code is automatically formatted before you commit:
   ```bash
   pre-commit install
   ```

## Running Tests

Run the full test suite using `pytest`:
```bash
pytest
```

## Linting and Code Style

This project uses `ruff` for linting and formatting, and `mypy` for static type checking. 
To run them manually:
```bash
ruff check .
ruff format .
mypy dbisamhelper
```

## Pull Request Process

1. Create a descriptive branch name `git checkout -b feature/sua-feature` ou `fix/seu-bug`.
2. Write tests for any new functionality or bug fixes.
3. Ensure all tests pass and linters report no errors.
4. Push your branch and open a Pull Request against `main`. Note that GitHub Actions will run the same checks.
