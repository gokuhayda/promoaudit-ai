# Matriz de aceitação

Requisito, onde está, como se confere e o resultado na versão 1.0.0-rc.4. Os testes ficam em `tests/`. PARCIAL e PENDENTE dizem o que falta.

| ID | Requisito | Onde | Como se confere | Resultado |
|---|---|---|---|---|
| A01 | Legado preservado e conferido por outra implementação | `regras.py`, `busca.py` | `test_promoaudit`, `test_nucleo`, `oraculo.py` | PASSA |
| A02 | Consulta ao cadastro federal, com falha explícita | `radar.py`, `rede.py` | `test_radar`, `test_rc2` | PARCIAL: formato e filtro do SCPC conferidos em resposta real, fora do programa; CAIXA nunca respondeu |
| A03 | Regra declarada, estrita e com lacunas | `regras.py`, `docs/FORMATO.md`, `schemas/` | `test_nucleo` | PASSA |
| A04 | Elegibilidade separada de número calculado | `busca.py` | `test_nucleo`, `test_harness` | PASSA |
| A05 | Estatística com hipóteses declaradas | `estatistica.py` | `test_nucleo`, `test_rc2` | PASSA |
| A06 | Datas, fuso e ordem dos fatos | `tempo.py` | `test_nucleo` | PASSA |
| A07 | Investigação com refutação, custo e ganho medidos | `investigar.py`, `contradicoes.py`, `harness/investigacao.py` | `test_investigacao`, `test_contradicoes`, `test_metodo` | PASSA em simulação |
| A08 | Informação legal só com fonte | `juridico.py`, `dados/juridico.json` | `test_divulgacao`, `test_investigacao` | PARCIAL: 10 normas centrais lidas em fonte oficial, com vigência por data; duas portarias lidas só em reprodução; sem revisão de advogado |
| A09 | Carimbo de tempo | `evidencias.py` | `test_investigacao` | PARCIAL: só com calendário local |
| A10 | Plugins instaláveis, com chamada por cliente | `plugin/` | `scripts/testar_clientes.py`, `test_mcp`, `test_plugin`, `test_distribuicao` | PASSA em Claude Code, Codex e Gemini CLI; demais NÃO TESTADOS. Exigências dos diretórios conferidas na documentação, sem submissão |
| A11 | Segurança | `rede.py`, `documentos.py`, `comandos.py` | `test_seguranca`, `test_mcp` | PASSA |
| A12 | Material reservado não sai | `scripts/gate_publicacao.py` | `test_gate` | PASSA |
| A13 | Desafios: metade regular, sem entregar a resposta | `desafios.py`, `quest.py`, `portal/` | `test_quest`, `scripts/testar_portal.py` | PASSA |
| A14 | Site sem conta, acessível e leve | `portal/` | `test_portal`, `scripts/testar_portal.py` | PASSA localmente; não publicado |
| A15 | Distribuição que instala do zero | `scripts/empacotar.py` | `scripts/testar_artefatos.py` | PASSA |
| A16 | Piloto com protocolo congelado | `specs/PILOTO.md`, `specs/BENCHMARK_V2.md`, `harness/benchmark*.py` | `test_benchmark`, `test_benchmark_v2` | PARCIAL: V1 executada por auditoria externa, **meta não atingida**; V2 registrada e não executada; casos reais não coletados |
| A17 | Contribuição não muda o critério que a avalia | `GOVERNANCE.md`, `.github/CODEOWNERS`, `lab/` | inspeção | PARCIAL: a trava depende de ativar a proteção no GitHub |
| A18 | Rascunho de denúncia sem envio | `juridico.py`, `dados/minutas/` | `test_divulgacao` | PASSA |
| A19 | Identidade e README nos dois idiomas | `marca/`, `README.md`, `README.en.md` | `test_plugin` | PASSA; endereços valem depois da publicação |
| A20 | Auditoria separada e autorização humana | `docs/TESTES.md` | auditoria por agente independente | PARCIAL: rc.2 e rc.3 auditadas no Antigravity e corrigidas; a rc.4 ainda não foi vista por auditor de fora. Falta a autorização do mantenedor |
| A21 | Divulgação responsável (bloqueia o lançamento) | `linguagem.py`, `divulgacao.py`, `comandos.py`, `docs/politicas/` | `test_linguagem`, `test_divulgacao`, `test_correspondencia` | PENDENTE: os contornos achados na rc.3 estão fechados e em teste; falta a reauditoria externa da rc.4 |
| C1 | Cupons e ofertas | `ofertas.py` | `test_ofertas` | PASSA |
| C2 | Lógica de descontos | `logica_comercial.py` | `test_logica_comercial` | PASSA |
| C3 | Preços e falsa Black Friday | `precos.py` | `test_precos`, `test_portal` | PASSA |
| C4 | Vídeo e propaganda | `skills/investigar-video`, `contradicoes.py` | `test_contradicoes` | PASSA no confronto; ver o vídeo depende do agente |
| C5 | Plugin primeiro, sem infraestrutura própria | `SPEC.md` | `test_plugin` | PASSA |
| C6 | Raciocínio ao contrário e evidência mínima | `mecanismo.py`, `metodo.py` | `test_mecanismo`, `test_metodo`, `harness/metodo.py` | PASSA |
| C7 | Dossiê e conferência antes do protocolo | `dossie.py`, `anexos.py` | `test_dossie`, `test_dossie_detalhe`, `test_anexos` | PASSA |
| C8 | Investigação cega e novidade no Quest | `investigar.py`, `metodo.py`, `harness/quest.py` | `test_metodo` | PASSA; a cegueira de quem participa é declarada |
| C9 | Caso administrativo | `acompanhamento.py` | `test_acompanhamento` | PASSA |
| C10 | Correspondência formal | `correspondencia.py` | `test_correspondencia` | PARCIAL: envio real só em servidor local; Gmail e Outlook NÃO HOMOLOGADOS |
| C11 | Versões arquivadas | `metodo.py` | `test_metodo` | PARCIAL: serviço inacessível no ambiente de teste |
