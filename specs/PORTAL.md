# SPEC: site

Vitrine, documentação e demonstração do plugin. Não substitui o plugin nem mantém dados.

- Páginas estáticas, sem conta, cookie, fonte externa ou medição de audiência. A política de segurança da página proíbe pedido a outro domínio.
- Português e inglês, celular a partir de 360 px, tema claro e escuro, teclado e movimento reduzido.
- As contas em JavaScript são iguais às do Python (`tests/test_portal.py`).
- A consulta de promoções abre o arquivo que a pessoa baixou da fonte oficial. O site não hospeda cópia do cadastro.
- `python scripts/testar_portal.py --axe ...` percorre as páginas em navegador real.

A publicação está em `.github/workflows/portal.yml` e só roda quando o mantenedor aciona à mão.
