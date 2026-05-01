# Если есть .venv — используем его. Иначе системный python (для CI / без venv).
PYTHON := $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi)
PIP := $(shell if [ -x .venv/bin/pip ]; then echo .venv/bin/pip; else echo pip; fi)

.PHONY: venv install demo run test clean

# Создать виртуальное окружение и поставить зависимости (рекомендуемый способ)
venv:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements.txt

install:
	$(PIP) install -r requirements.txt

# Полный прогон без LLM-ключа — для ревьюера
demo:
	$(PYTHON) -m agent.cli run \
		--vacancies data/vacancies.csv \
		--criteria data/criteria.md \
		--output reports/report.md \
		--mock

# Прогон с реальным Gemini (нужен GEMINI_API_KEY в .env)
run:
	$(PYTHON) -m agent.cli run \
		--vacancies data/vacancies.csv \
		--criteria data/criteria.md \
		--output reports/report.md

test:
	$(PYTHON) -m pytest -v tests/

clean:
	rm -rf reports/*.md reports/*.log .cache/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
