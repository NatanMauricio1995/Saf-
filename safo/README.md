# Safô — Rotas Seguras · Petrópolis/RJ

**Projeto acadêmico. Etapa 1 aprovada; Etapa 2 com malha real construída e validada para diagnóstico.**
Não é produto de navegação operacional. Faltam dados oficiais de risco e pontos de apoio,
validação de relevo/curvatura e licenças do grafo combinado. Nenhum backend HTTP ou app foi iniciado.

## Começar

Leia [etl/README.md](etl/README.md) para comandos Windows/Linux, fontes, instalação e
processamento. O ZIP inclui todo o motor Python da Etapa 1 e os módulos da Etapa 2.
Os arquivos brutos e derivados não são distribuídos; gere-os localmente pelos scripts.

## Organização

- `backend/app/`: motor de roteamento aprovado, acessos por uso veicular e avisos ETL.
- `backend/tests/`: regressão da Etapa 1.
- `etl/`: download, recorte, grafo, elevação, zonas/pontos, índice e validação.
- `etl/tests/`: testes de ETL.
- `etl/resultados/`: saídas reais dos testes, auditoria do processamento, fontes e hashes.
- `docs/`: documentação oficial, decisões e registro histórico da Etapa 1.

## Estado das etapas

1. Motor — aprovado pelo usuário; testes de regressão preservados.
2. ETL — grafo real de diagnóstico construído e recarregado; pendências DFC e validação física.
3. API — não iniciada.
4. App — não iniciado.
5. Validação de campo e APK — não concluídos.

Dados, licenças e atribuições: consulte `etl/README.md`.
