.PHONY: all data model test clean

all: data model test

data:            ## база, проверки качества, отчёты и CSV
	python -m pipeline.run

model: data      ## Excel-модель оценки из проверенных данных
	python -m model.build_model

test:            ## тесты
	python -m pytest -q

clean:
	rm -f apex_capital.db
