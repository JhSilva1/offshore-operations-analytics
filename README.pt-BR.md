# Offshore Operations Analytics Dashboard (OOAD)

[![CI](https://github.com/JhSilva1/offshore-operations-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/JhSilva1/offshore-operations-analytics/actions/workflows/ci.yml)

[Read in English](README.md)

> **Projeto de portfólio com dados simulados.**
> Este é um projeto pessoal e independente. Todas as embarcações, equipamentos, custos e incidentes são fictícios e gerados por código.
> Não há vínculo, endosso ou dados fornecidos por nenhuma empresa. Nenhum valor deste repositório é parâmetro oficial da indústria.

O OOAD é uma plataforma web para monitorar e analisar operações simuladas de apoio offshore: frota, saúde dos equipamentos, manutenção, consumo de combustível, custos operacionais e emissões estimadas de CO₂. Ele combina um backend FastAPI, um dashboard React, um pipeline de dados e um relatório Power BI sobre um modelo estrela. Um assistente de IA que explica os indicadores sem nunca calculá-los (fase 6) pode vir depois.

![Dashboard executivo com oito cartões de KPI e gráficos mensais, todos com dados simulados](docs/images/dashboard.png)

## Status do projeto

| Fase | Escopo | Status |
| --- | --- | --- |
| 1 | Planejamento: requisitos, arquitetura, modelo de dados | Concluída |
| 2 | Fundação técnica: Docker, PostgreSQL, FastAPI, React, migrations, CI | Concluída |
| 3 | Engenharia de dados: gerador sintético e ETL | Concluída |
| 4 | MVP: dashboard, frota, equipamentos, manutenção, combustível, custos, login e perfis | Concluída |
| 5 | Business intelligence: modelo estrela e Power BI | Concluída |
| 6 | IA: detecção de anomalias e assistente | Concluída |
| 7 | Missões, HSE, alertas, log de auditoria, relatórios avançados | Concluída |
| 8 | Qualidade, publicação, deploy opcional no Azure | Planejada (opcional) |

O andamento dia a dia, com a evidência de cada etapa, está em [PROJECT_STATUS.md](PROJECT_STATUS.md) (em inglês).

## O que ele faz

- **Dashboard executivo:** 8 KPIs (utilização da frota, custo operacional total, variação orçamentária, consumo de combustível, CO₂ estimado, MTBF, MTTR, conformidade da manutenção) para qualquer período e embarcação, com gráficos mensais e tabela por embarcação.
- **Frota:** lista com busca, filtros, ordenação e paginação; detalhe da embarcação; formulários de cadastro e edição para os perfis que podem editar.
- **Equipamentos:** saúde de cada item em relação a faixas normais simuladas, e leituras de sensores (temperatura, pressão, vibração) de 7 dias a 1 ano.
- **Manutenção:** ordens de serviço com filtros e sinal de atraso; abrir, iniciar, concluir e cancelar; confiabilidade por embarcação e tipo de equipamento.
- **Combustível e custos:** tendência de consumo, consumo por modo de operação, CO₂ estimado, lançamentos de custo e custo contra orçamento por mês e categoria.
- **Login e perfis:** cinco perfis com permissões diferentes. A sessão fica num cookie httpOnly; o Visualizador não vê custos nem exporta; toda alteração e toda exportação ficam na auditoria.
- **Exportação CSV** das listas filtradas de embarcações, combustível, custos, missões, alertas, eventos de HSE e auditoria, para os perfis que podem exportar; todo download é auditado.
- **Detecção de anomalias:** estatística marca picos e desvios lentos dos sensores antes das falhas (72 de 73 desvios encontrados, aviso mediano de 4,8 dias nos dados simulados); os alertas aparecem na página do equipamento.
- **Assistente:** perguntas em inglês respondidas por um modelo local (Ollama, gratuito, nada sai da máquina) que só pode chamar seis ferramentas somente leitura; todo número é conferido contra o resultado das ferramentas e mostrado com a fonte; pedidos para alterar dados e SQL são recusados. Um resumo executivo do período no dashboard segue as mesmas regras.
- **Missões:** lista, detalhe, desempenho (% no prazo, atraso, variação de custo) e uma linha do tempo de seis semanas por embarcação; só leitura, vêm do pipeline.
- **Alertas:** quatro regras fixas os geram depois de cada carga (episódios de anomalia nos sensores, estouro de orçamento, manutenção atrasada, equipamento em falha); o menu mostra quantos aguardam; os perfis autorizados reconhecem e resolvem, e toda ação é auditada.
- **HSE:** eventos de segurança e horas trabalhadas simulados; taxas de lesões registráveis, com afastamento e de quase acidentes por 200.000 horas, por mês e por embarcação, e dias desde o último afastamento. Simulado, marcado como sem valor de referência.
- **Log de auditoria:** quem fez o quê e quando, para o administrador; o registro só aceita inclusões no banco.
- **Gráficos acessíveis:** todo gráfico tem uma visão em tabela com os mesmos números, e toda página tem estados de carregamento, vazio e erro.

| Leituras de equipamento | Ordens de manutenção | Custo contra orçamento |
| --- | --- | --- |
| ![Leituras de sensores de um gerador diesel simulado em um ano, com os pontos fora da faixa marcados](docs/images/equipment-readings.png) | ![Lista de ordens de manutenção com filtros e sinal de atraso](docs/images/maintenance.png) | ![Página de custos com variação orçamentária e custo mensal contra orçamento](docs/images/costs.png) |
| **Linha do tempo das missões** | **Alertas** | **HSE** |
| ![Gráfico de Gantt de seis semanas com uma faixa por embarcação; missões concluídas, em andamento e planejadas, e o tempo após o fim planejado listrado](docs/images/missions-timeline.jpg) | ![Página de alertas com contagens por gravidade, filtros e alertas com links e botões de reconhecer e resolver](docs/images/alerts.jpg) | ![Página de HSE com as taxas de lesões registráveis, com afastamento e de quase acidentes, dias desde o último afastamento e quase acidentes e lesões por mês](docs/images/hse.jpg) |

A interface está em inglês.

## Assistente

Perguntas sobre os dados simulados, respondidas por um modelo local pequeno com ferramentas somente leitura. Os números nunca vêm do modelo: o backend roda as ferramentas, confere cada número da resposta e cita a fonte. Como funciona e suas proteções: [docs/assistant.md](docs/assistant.md) (em inglês). As sete perguntas de exemplo com o modelo local, cada uma conferida contra uma referência: [docs/assistant-acceptance.md](docs/assistant-acceptance.md) (7 de 7).

![O assistente respondendo "What was fleet utilization in March 2026?" com 55,5% e a fonte, os KPIs do dashboard de março de 2026 (a espera do modelo local foi encurtada)](docs/images/assistant-demo.gif)

## Relatório Power BI

Cinco páginas sobre um modelo estrela de views (4 dimensões, 8 fatos) que o Power BI lê com um papel de banco somente leitura. Todo número nelas é igual ao da API para o mesmo período e embarcação. Como é construído e conferido: [docs/bi.md](docs/bi.md) (em inglês).

| Executivo | Combustível e CO₂ |
| --- | --- |
| ![Página executiva do Power BI com os 8 KPIs, utilização e custo contra orçamento por mês](docs/images/powerbi-executive.jpg) | ![Página de combustível do Power BI com consumo por mês e por modo de operação](docs/images/powerbi-fuel.jpg) |
| **Manutenção e confiabilidade** | **Custo contra orçamento** |
| ![Página de manutenção do Power BI com falhas por mês e MTBF por tipo de equipamento](docs/images/powerbi-maintenance.jpg) | ![Página de custos do Power BI com custo contra orçamento por mês e custo por categoria](docs/images/powerbi-cost.jpg) |
| **Missões e HSE** | |
| ![Página do Power BI com o desempenho das missões e as taxas de HSE, missões no prazo e quase acidentes e lesões por mês, e uma tabela por embarcação](docs/images/powerbi-missions-hse.jpg) | |

## Stack

- **Backend:** Python 3.14, FastAPI, SQLAlchemy 2.1, Pydantic 2, Alembic, PostgreSQL 18
- **Frontend:** React 19, TypeScript, Vite 8, Tailwind CSS 4, React Router, TanStack Query, Recharts
- **Dados:** Pandas, NumPy, Faker; gerador com semente e ETL idempotente com relatório de qualidade
- **Qualidade:** Pytest (contra um PostgreSQL real), Ruff, Vitest e Testing Library, GitHub Actions (lint, testes, cobertura mínima, builds Docker, varredura de segredos com Gitleaks), Dependabot
- **Infraestrutura:** Docker Compose; deploy no Azure é opcional e só após aprovação de custos
- **BI:** um modelo estrela de views no PostgreSQL lido pelo Power BI Desktop (medidas DAX, salvo como projeto do Power BI no Git) por um papel de banco somente leitura
- **Planejado:** um LLM local ou gratuito atrás de ferramentas somente leitura (fase 6)

As versões exatas ficam fixadas nos lockfiles.

## Arquitetura em um parágrafo

Um monólito modular. O backend é organizado por módulo funcional (`auth`, `fleet`, `equipment`, `maintenance`, `fuel`, `costs`, `dashboard`, `audit`), e cada módulo tem suas camadas de rota, serviço e repositório. O PostgreSQL é a fonte única dos cálculos de KPI: cada KPI tem uma consulta SQL de referência em `analytics/sql/kpi/`, e a API executa essa consulta, então um KPI mostra o mesmo valor em todo lugar (as medidas do Power BI são testadas contra essas consultas). A API se conecta com um papel de banco que não apaga linhas nem altera o schema. A camada de IA (fase 6) nunca vai acessar o banco diretamente; só vai interpretar resultados de ferramentas predefinidas e somente leitura.

Veja [docs/architecture.md](docs/architecture.md), o [catálogo de KPIs](docs/kpi-catalog.md) e os [registros de decisão de arquitetura](docs/decisions/). Regras e comandos para trabalhar no código: [docs/development-guide.md](docs/development-guide.md). A documentação técnica está em inglês.

## Estrutura do repositório

```text
backend/          Aplicação FastAPI, migrations, testes
frontend/         SPA em React + TypeScript
pipelines/        Gerador de dados sintéticos e ETL
data/             Dados gerados (só amostras são versionadas)
analytics/        SQL de referência dos KPIs; projeto do Power BI (powerbi/)
infrastructure/   Templates do Azure (fase 8)
docs/             Arquitetura, dicionário de dados, catálogo de KPIs, ADRs, guias
scripts/          Scripts auxiliares em PowerShell
```

## Como rodar

Pré-requisitos: Docker Desktop com WSL 2, Git, uv e Node.js 26 LTS. O passo a passo completo, de uma pasta vazia até o portal com dados, está em [docs/installation.md](docs/installation.md). Em resumo, na raiz do repositório:

1. Copie `.env.example` para `.env` e preencha com suas próprias senhas locais.
2. Suba o banco, aplique as migrations e habilite o papel da API.
3. Gere os dados simulados (`--seed 42`) e carregue-os com o ETL.
4. Crie as contas de demonstração e rode `docker compose up -d --build`.
5. Abra <http://localhost:8080> e entre.

Contas de demonstração, uma por perfil, todas com a `DEMO_USERS_PASSWORD` que você definiu no `.env`:

| E-mail | Perfil |
| --- | --- |
| `demo.admin@ooad.example` | Administrator |
| `demo.operations@ooad.example` | Operations Manager |
| `demo.maintenance@ooad.example` | Maintenance Analyst |
| `demo.analyst@ooad.example` | Data Analyst |
| `demo.viewer@ooad.example` | Viewer |

A documentação da API (Swagger) fica em <http://localhost:8000/docs>. Como rodar os testes: [docs/testing.md](docs/testing.md).

## Limitações conhecidas

- Todos os dados são simulados; faixas normais, preços e intervalos são premissas da simulação, não números da indústria ([simulation-assumptions.md](docs/simulation-assumptions.md)).
- O CO₂ é uma estimativa a partir do combustível queimado (densidade assumida de 0,85 t/m³ × 3,206 t de CO₂ por t, o fator padrão do EU MRV), não um valor reportado.
- A interface está só em inglês e só em tema escuro.
- O assistente precisa de um modelo local (Ollama) ou de um gratuito na nuvem; num processador, uma resposta leva de um a dois minutos.
- A sessão dura 60 minutos, sem refresh token.
- No portal só se alteram embarcações, ordens de manutenção e o estado dos alertas; missões, HSE e o resto vêm do pipeline.
- Eventos e taxas de HSE são simulados; as taxas não servem de referência para nenhuma frota real.
- Os alertas são gerados por um comando rodado depois de cada carga, não de forma contínua.

## Licença

[MIT](LICENSE)
