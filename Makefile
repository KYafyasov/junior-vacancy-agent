.PHONY: install demo run test clean

install:
	pip install -r requirements.txt

# Полный прогон без LLM-ключа — для ревьюера
demo:
	python -m agent.cli run \
		--vacancies data/vacancies.csv \
		--criteria data/criteria.md \
		--output reports/report.md \
		--mock

# Прогон с реальным Gemini (нужен GEMINI_API_KEY в .env)
run:
	python -m agent.cli run \
		--vacancies data/vacancies.csv \
		--criteria data/criteria.md \
		--output reports/report.md

test:
	pytest -v tests/

clean:
	rm -rf reports/*.md reports/*.log
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
