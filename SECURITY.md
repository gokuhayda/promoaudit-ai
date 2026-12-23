# Segurança

**Falha neste projeto:** use "Report a vulnerability" na aba Security do repositório. Não abra issue pública.

**Falha encontrada numa loja:** não relate aqui. Avise a empresa e siga [AUTHORIZED_TESTING_POLICY](docs/politicas/AUTHORIZED_TESTING_POLICY.md).

O que o programa faz para se proteger está em "Ameaças tratadas", no [SPEC.md](SPEC.md). Dois limites:

- O modelo de IA ainda pode obedecer a um texto malicioso com as outras ferramentas que tiver. Dê a ele só as permissões de que precisa.
- O servidor MCP lê e grava na pasta de trabalho. Aponte `PROMOAUDIT_PASTA` para uma pasta própria.
