# Segurança

**Falha neste projeto:** use "Report a vulnerability" na aba Security do repositório. Não abra issue pública.

**Falha encontrada numa loja:** não relate aqui. Avise a empresa e siga [AUTHORIZED_TESTING_POLICY](docs/politicas/AUTHORIZED_TESTING_POLICY.md).

O que o programa faz para se proteger está em "Ameaças tratadas", no [SPEC.md](SPEC.md). Os limites:

- O modelo de IA ainda pode obedecer a um texto malicioso com as outras ferramentas que tiver. Dê a ele só as permissões de que precisa.
- **Selo de aprovação.** Mensagem aprovada, percurso da Quest e certificado levam assinatura feita com uma chave guardada em `~/.promoaudit/.selo`. Isso pega alteração do arquivo por outro programa, cópia para outro computador e reenvio da mesma aprovação. **Não impede** quem controla a sua conta: essa pessoa lê a chave e assina de novo. Por isso a aprovação ainda é pedida a você, no terminal ou na janela do aplicativo, e a mensagem enviada é relida.
- **Filtro de linguagem.** É lista de padrões. Barra o que conhece, inclusive escrito com entidade HTML, letra parecida ou em linhas separadas. Uma acusação nova pode passar: leia a prévia.
- **Cofre pessoal.** Só o seu usuário lê o arquivo, mas ele não é cifrado.
- **Fotos, áudio e vídeo** são lidos por programas do seu computador. Um arquivo malicioso pode explorar falha desses programas; mantenha-os atualizados.
- O servidor MCP lê e grava na pasta de trabalho. Aponte `PROMOAUDIT_PASTA` para uma pasta própria.
