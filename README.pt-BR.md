# Offshore Operations Analytics Dashboard (OOAD)

[![CI](https://github.com/JhSilva1/offshore-operations-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/JhSilva1/offshore-operations-analytics/actions/workflows/ci.yml)

[Read in English](README.md)

> **Projeto de portfólio com dados simulados.**
> Este é um projeto pessoal e independente. Todas as embarcações, equipamentos, custos e incidentes são fictícios e gerados por código.
> Não há vínculo, endosso ou dados fornecidos por nenhuma empresa. Nenhum valor deste repositório é parâmetro oficial da indústria.

O OOAD é uma plataforma web para monitorar e analisar operações simuladas de apoio offshore: frota, saúde dos equipamentos, manutenção, consumo de combustível, custos operacionais e emissões estimadas de CO₂. Ele combina um backend FastAPI, um dashboard React, um pipeline de dados, uma camada analítica em Power BI e, mais adiante, um assistente de IA que explica os indicadores sem nunca calculá-los.

## Status do projeto

| Fase | Escopo | Status |
| --- | --- | --- |
| 1 | Planejamento: requisitos, arquitetura, modelo de dados | Concluída |
| 2 | Fundação técnica: Docker, PostgreSQL, FastAPI, React, migrations, CI | Concluída |
| 3 | Engenharia de dados: gerador sintético e ETL | Em andamento |
| 4 | MVP: dashboard, frota, equipamentos, manutenção, combustível, custos | Planejada |
| 5 | Business intelligence: views analíticas e Power BI | Planejada |
| 6 | IA: detecção de anomalias e assistente | Planejada (opcional) |
| 7 | Missões, HSE, relatórios avançados, alertas | Planejada (opcional) |
| 8 | Qualidade, publicação, implantação opcional no Azure | Planejada (opcional) |

Ainda não há nada executável. Esta seção é atualizada quando cada fase é entregue com evidência.

## Stack planejada

- **Backend:** Python 3.14, FastAPI, SQLAlchemy 2.1, Pydantic 2, Alembic, PostgreSQL 18
- **Frontend:** React 19, TypeScript, Vite 8, Tailwind CSS 4, React Router, Recharts, TanStack Query
- **Dados:** Pandas, NumPy, Faker, pipeline ETL com relatórios de qualidade
- **BI:** Power BI Desktop, DAX, views em modelo estrela no PostgreSQL
- **Qualidade:** Pytest, Ruff, Vitest, GitHub Actions (lint, testes com PostgreSQL real, build das imagens Docker, varredura de segredos com Gitleaks), Dependabot
- **Infraestrutura:** Docker Compose localmente; implantação no Azure é opcional e só após aprovação de custos

As versões exatas são travadas em lockfiles quando cada parte é criada.

## Arquitetura em um parágrafo

Um monólito modular. O backend é organizado por módulo funcional (`fleet`, `equipment`, `maintenance`, `fuel`, `costs`, `dashboard`, `auth`), e cada módulo tem suas camadas de router, serviço e repositório. O PostgreSQL é a fonte única dos cálculos de KPI: a API e o Power BI leem as mesmas views analíticas, então um KPI mostra o mesmo valor em todo lugar. A camada de IA (fase 6) nunca acessa o banco diretamente; ela só interpreta resultados devolvidos por ferramentas predefinidas e somente leitura.

Veja [docs/architecture.md](docs/architecture.md) e os [registros de decisão arquitetural](docs/decisions/). Regras e comandos para trabalhar no código: [docs/development-guide.md](docs/development-guide.md) (em inglês).

## Estrutura do repositório

```text
backend/          Aplicação FastAPI, migrations, testes
frontend/         SPA em React + TypeScript
pipelines/        Gerador de dados sintéticos e ETL
data/             Dados gerados (só as amostras são versionadas)
analytics/        Views SQL e arquivos do Power BI
infrastructure/   Templates do Azure (fase 8)
docs/             Arquitetura, dicionário de dados, catálogo de KPIs, ADRs
scripts/          Scripts auxiliares em PowerShell
```

## Como executar

Por enquanto rodam o banco de dados, o endpoint de saúde do backend e um portal web com um card de status do sistema ao vivo. Veja [docs/installation.md](docs/installation.md) (em inglês). Pré-requisitos: Docker Desktop com WSL 2, Git, uv e Node.js 26 LTS.

## Licença

[MIT](LICENSE)
