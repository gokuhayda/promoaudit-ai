"""Barreira única do que sai em nome de alguém: acusação, conclusão atribuída ao PromoAudit e dado pessoal.

Relatório, minuta, cartão, certificado, relato, compartilhamento, CLI e MCP passam por `bloqueios`. O portal usa os
mesmos padrões, gerados por `padroes_js`. É uma rede por padrões, não uma garantia: frase nova passa. Por isso a
leitura humana é obrigatória.
"""
import base64
import binascii
import html
import html.entities
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from string import ascii_letters
from urllib.parse import unquote, urlsplit

# Letras de outros alfabetos, ou variantes sem decomposição, que se leem como latinas.
PARECIDAS = {k: v for grupo, v in (
    ("аɑα⍺ᴀɐ", "a"), ("вβʙßв", "b"), ("сϲᴄⅽ", "c"), ("ԁɗđᴅⅾ", "d"), ("еєεҽᴇə", "e"), ("ƒғꜰ", "f"), ("ɡցǥɢ", "g"), ("һнʜհ", "h"), ("іıιɩӏɪⅰǀ", "i"), ("јʝᴊ", "j"),
    ("кκᴋⲕ", "k"), ("ⅼʟłւ", "l"), ("мᴍⅿ", "m"), ("иηɴпոռ", "n"), ("оοσөøᴏօ", "o"), ("рρᴘ", "p"), ("ԛզ", "q"), ("ʀгɾ", "r"), ("ѕꜱƽ", "s"), ("тτᴛŧ", "t"), ("υцᴜսʊ", "u"),
    ("ѵνᴠⅴ", "v"), ("ѡωԝᴡ", "w"), ("хχⅹ×", "x"), ("уүγʏ", "y"), ("ᴢʐ", "z")) for k in grupo}


def _mais_parecidas():
    """Letra latina com traço, anel, quadrado etc., pelo nome que o Unicode dá a ela."""
    for faixa in (range(0x80, 0x2E80), range(0xA720, 0xAB70), range(0x1F100, 0x1F200)):
        for n in faixa:
            c = chr(n)
            m = re.search(r"(?:LATIN (?:SMALL|CAPITAL|LETTER SMALL CAPITAL) (?:LETTER )?|INDICATOR SYMBOL LETTER |LATIN CAPITAL LETTER )(?:TURNED |OPEN |REVERSED |BARRED |CLOSED |SCRIPT |SIDEWAYS )*([A-Z]|ALPHA|ESH|IOTA|UPSILON)(?: |$)", unicodedata.name(c, ""))
            if m and unicodedata.normalize("NFKD", c)[0] not in ascii_letters:
                PARECIDAS.setdefault(c, {"ALPHA": "a", "ESH": "s", "IOTA": "i", "UPSILON": "u"}.get(m[1], m[1].lower()))


_mais_parecidas()
_TAB = str.maketrans(PARECIDAS)
DIGITOS = {chr(n): str(unicodedata.decimal(chr(n))) for n in (*range(0x660, 0x1100), *range(0x17E0, 0x1C60), *range(0xA620, 0xAC00), *range(0x104A0, 0x1E960)) if unicodedata.category(chr(n)) == "Nd"}
# Algarismo dentro de círculo, parêntese ou quadrado (①, ⑸, ⒈, ❶): sem isto, o parêntese separa os algarismos de um CPF.
DIGITOS |= {chr(n): str(unicodedata.digit(chr(n))) for n in (*range(0x2460, 0x2500), *range(0x2776, 0x2794), *range(0x1F100, 0x1F10B)) if unicodedata.digit(chr(n), None) is not None}
_DIG = str.maketrans(DIGITOS)
LEET = {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i", "|": "l", "8": "b", "9": "g"}
_LEET = str.maketrans(LEET)
ACUSACAO_PADRAO = (
    r"\b(fraud\w*|defraud\w*|crim[ei]\w*|golp\w*|estelionat\w*|roub\w*|furt(o|ou|aram|ar|ad[oa]s?|ando)|ladr(ao|oes|a|as|oagem)|quadrilha|corrup\w*|desonest\w*|(?<!farmacia de )(?<!farmacias de )manipul\w*|armac(ao|oes)|marmelada|fars(a|as|ante|antes)|forj\w*|trapac\w*|"
    r"engan(ou|aram|a|am|ar|ando|ad[oa]s?|osa|oso|osas|osos|acao|acoes|ador\w*)|mentir(a|as|am|os[oa]s?)|mentindo|mentiu|mentem|mente(?= (para|pro|ao|aos|sobre))|(?<=loja )mente|(?<=empresa )mente|(?<=promotora )mente|(?<=rede )mente|embols(ou|aram|ando)|embuste\w*|falcatrua\w*|maracutaia\w*|falsific\w*|adulter\w*|ilegal\w*|ilicit\w*|les(ou|aram|ando|ar)(?= (o|os|a|as|consumidor|cliente|participante)\b)|lesou|lesaram|dolo|dolos[oa]s?|dolosamente|(de |por |com |sua |tanta )?ma-fe|ma fe|apropriacao indebita|apropriou-se indevidamente|picaret\w*|viciad[oa]s?|"
    r"cartas marcadas|ludibri\w*|burl(a|as|ou|aram|ar|ado|ando|aria)|vigaric\w*|vigarist\w*|calot\w*|tramoi\w*|mutret\w*|trambiq\w*|tape(ou|aram|acao)|pilant\w*|pilantr\w*|surrupi\w*|fajut\w*|conluio\w*|propina\w*|suborn\w*|mafi(a|oso|osa|osos)|"
    r"bandid\w*|safad\w*|charlata\w*|enrol(ou|aram|acao)|afan(ou|aram)|(sorteio|promocao|concurso) de fachada|(armou|armaram|direcion(ou|aram|ado|ada)) (o |a |esse |este )?(resultado|sorteio|premio|apuracao|numero)|(resultado|sorteio|premio) (foi )?direcionado|sorteio (armado|arranjado|combinado|comprado|falso|viciado|de mentira)|jogo de cartas|pass(a|ou|aram|ando) a perna|mao grande|lavagem de dinheiro|desvi(ou|aram) (o |os )?(premios?|dinheiro|valor(es)?)|"
    r"(faz|fez|fazem|fizeram|tem|via|com|usa|usam) caixa ?(2|dois)|(e|foi|um|uns|artigo|art[. ]*) ?171(?!\d|[.,]\d)|estaf(a|as|ador\w*|aron)|"
    r"scam\w*|rigg(ed|ing)|stole\w*|steal\w*|theft|thie(f|ves)|cheat\w*|swindl\w*|dishonest\w*|lying|illegal\w*|forged|forgery|deceiv\w*|decei(t|tful)|crook\w*|sonega\w*|extors\w*|extorqu\w*|cambalach\w*|delit(o|os|uos[oa]s?)|delinqu\w*|negociatas?|ponzi|piramide financeira|esquema (de )?piramide|testas? de ferro|(ganhador|vencedor|contemplad|sortead|premiad)\w* (laranja|fantasma|fake|fals[oa]|inventad[oa]|de mentira)s?|(empresa|loja)s? (laranja|fantasma|fake)s?|fals[oa]s? (sorteio|promocao|promocoes|concurso|ganhador|vencedor|contemplad|premi(o|acao)|rifa)\w*|(sorteio|promocao|promocoes|concurso|premio|rifa|campanha)s? (fake|fantasma|de araque|pra ingles ver|para ingles ver)|(fez|fizeram|faz|fazem) (todo mundo |todos |os clientes |a gente )?de (bob[oa]|otari[oa]|trouxa|palhac[oa])s?|pass(ou|aram) (a gente |todos |os clientes |o consumidor )?(pra|para) tras|gato por lebre|fake (winner|draw|giveaway|sweepstakes?|raffle)s?|pyramid scheme|extort\w*|lied|liars?|hoax\w*|sham|bogus|embezzl\w*|brib(e|es|ed|ery)|con (artists?|job)|ripp(ed|ing) off|corrupt\w*)\b")
_COISA = r"(fraudes?|crimes?|dolo|golpes?|manipulacao|ilegalidade|falsificacao|adulteracao|ma-fe|irregularidade|extorsao|sonegacao|delitos?|piramide financeira)"
_LISTA = rf"{_COISA}(( ?, | ou | nem | e )(de )?{_COISA}){{0,3}}"
# Ressalva honesta. Só vale se o resto da frase não a desmente (CONTRADIZ), e a citação de norma, se ninguém é acusado de violá-la (PRATICOU).
INOCENTES_PADRAO = (
    rf"\b(nao (ha|houve|encontrei|achei|vi|existe|existem|foi encontrad[oa]|tenho)|sem|nenhum[a]?) (qualquer |nenhum[a]? )?(indicios?|sinal|sinais|provas?|evidencias?) de {_LISTA}"
    rf"|\bnao (houve|ocorreu) (nenhuma? )?{_COISA}(?= *([.;!\n]|$))|\b(em|nos) casos? de {_COISA}\b|\bno evidence of (fraud|crime)\b|\bprocurei (indicios? de )?{_COISA} e nao (achei|encontrei)\b"
    rf"|\bnao (e|sao|constitui|significa|representa|implica|configura) (uma |um )?(acusacao|prova|demonstracao|conclusao|declaracao( oficial)?|chance|probabilidade|indicio)( (nem|ou) (uma |um )?(prova|declaracao( oficial)?|acusacao|conclusao|indicio))* (de |sobre )(uma )?{_LISTA}"
    rf"|\bnem (uma )?(prova|declaracao( oficial)?|acusacao) de {_LISTA}|\bnao (prova|demonstra|comprova|indica|significa|sugere) (a existencia de |que houve )?{_LISTA}(?= *([.,;:)!\n]|$))"
    rf"|\bnao (afirmo|alego|acuso|sugiro|digo|dizemos|afirmamos|alegamos|estou (acusando|afirmando|alegando|dizendo)|quero dizer)( [a-z]+){{0,4}} {_LISTA}"
    r"|\b(is|are) (not|neither) (an? )?(accusation|proof|evidence|finding)( (n?or|of) (an? )?(accusation|proof|evidence|finding))* of (fraud|crime|wrongdoing)\b|\b(does|do) not (prove|show|mean|imply) (fraud|a crime|wrongdoing)\b"
    r"|\b(meus?|minhas?) [a-z]+ (foi |foram )?(roubad|furtad)[oa]s?\b")
NORMA_PADRAO = (r"\b(art(igo)?[. ]*37|cdc|codigo de defesa do consumidor|sobre|define|proibe)\b[^.\n]{0,40}\b(publicidade|propaganda) enganosa\b|\b(publicidade|propaganda) enganosa\b(?=[ ,(]{1,3}(conforme |segundo |nos termos d[oe] |do )?(o )?(art(igo)?[. ]*37|cdc\b))"
                r"|\b(regulamento|regras?|item|clausula|lei|norma|portaria|artigo)\b[^.;\n]{0,40}\b(proib\w*|ved\w*|preve\w*|diz(em)? que|desclassifica\w*|pun\w*|exclu\w*)\b[^.;\n]{0,40}\b(fraud\w*|ilicit\w*|ilegal\w*|manipul\w*|falsific\w*|adulter\w*|crim\w*|delit\w*)")
# Quem é chamado de alguma coisa: palavra que rotula pessoa ou empresa. Dentro de uma ressalva, desfaz a ressalva.
ROTULO_PADRAO = (r"\b(ladr(ao|oes|a|as)|golpistas?|estelionatari\w*|bandid\w*|vigarist\w*|pilantr\w*|picaret\w*|charlata\w*|safad\w*|mafi\w*|trapaceir\w*|caloteir\w*|trambiqueir\w*|farsantes?|farsas?|mentiros\w*|desonest\w*|corrupt[oa]s?|"
                 r"quadrilha|falcatruas?|embust\w*|maracutaias?|marmelada|roub(ou|aram)|crooks?|thie(f|ves)|scam\w*|liars?)\b")
# Rótulo que também aparece em regulamento ("cadastro fraudulento"): só acusa ligado a um sujeito.
ROTULO_BRANDO = r"(fraudador\w*|fraudulent\w*|criminos\w*|falsificador\w*|manipulador\w*|enganador\w*|enganos\w*|delinquent\w*|ilega(l|is)|ilicit[oa]s?|fraude|golpe|crime|mentira)"
# Cláusula de norma fala em geral. Palavra fora desta lista (nome de empresa, "essa loja") quer dizer que ela fala de alguém.
PALAVRAS_DE_NORMA = set("a ao aos as o os e em de do da dos das no na nos nas com por para se que como qual quais sobre contra um uma ou nem sem entre ate pelo pela pelos pelas qualquer quaisquer todo toda todos todas outro outra outros outras seu sua seus suas "
                        "participante participantes participar participacao participacoes concorrente concorrentes cadastro cadastros cadastrar inscricao inscricoes pessoa pessoas terceiro terceiros interessado interessados consumidor consumidores cliente clientes ganhador ganhadores contemplado contemplados sorteado sorteados "
                        "uso usar utilizar utilizacao meio meios conduta condutas ato atos pratica praticas caso casos tentativa tentativas suspeita suspeitas indicio indicios forma formas tipo tipos fim fins comportamento atitude atividade atividades acao acoes acesso "
                        "nota notas cupom cupons documento documentos dado dados informacao informacoes numero numeros comprovante comprovantes compra compras bilhete bilhetes codigo codigos elemento elementos sorte resultado resultados sorteio sorteios premio premios promocao promocoes campanha campanhas concurso concursos apuracao rifa rifas "
                        "robo robos sistema sistemas automatico automaticos eletronico eletronicos artificial artificiais publicidade propaganda anuncio anuncios oferta ofertas preco precos autorizacao previa automaticamente imediatamente sumariamente comprovada comprovadas comprovado comprovados "
                        "haja houver seja sejam for forem configure configurem caracterize caracterizem constitua constituam envolva envolvam realizar obter burlar tentar tente tentarem agir agirem agindo cdc codigo defesa define art artigo trata tratam fala falam dispoe dispoem refere respeito mediante conforme quem quando inclusive bem tambem e/ou".split())
_GENERICO = r"(fraud(e|es|ar|arem|ador|adores|ulent[oa]s?)|ilicit\w*|ilega(l|is|lidade\w*)|manipul(ar|arem|acao|acoes)|falsific(ar|arem|acao|acoes|ad[oa]s?)|adulter(ar|arem|acao|acoes|ad[oa]s?)|crimes?|criminos[oa]s?|delit\w*|dolo|dolos[oa]s?|golpes?|ma-fe|ma fe|enganosa|estelionato|burlar)"
CONTRADIZ_PADRAO = r"\b(certeza|comprov\w*|prov(a|ad[oa]|ou|aram)|sim|maior|melhor|clar[oa]|evidente\w*|obvi\w*|certo|proof|proven|certain\w*|clear\w*|obvious\w*)\b"
PRATICOU_PADRAO = r"\b(pratic\w*|comet\w*|fez|fizeram|faz|houve|incorr\w*|viol\w*|descumpr\w*|e o que|foi o que)\b"
_VERBO = (r"(conclu\w*|afirm\w*|comprov\w*|declar\w*|confirm\w*|denunci\w*|acus\w*|prov(a|ou)|atest\w*|certific\w*|mostr\w*|demonstr\w*|detect\w*|identific\w*|descobr\w*|ach(a|ou)|encontr\w*|revel\w*|apont\w*|"
          r"diz(em)?|disse|(re|des|a)prov\w*|constat\w*|diagnostic\w*|determin\w*|julg\w*|emitiu|homolog\w*|chancel\w*|ratific\w*|sentenci\w*|decret\w*|reconhec\w*|conden\w*|garant\w*|proves?|proved|confirms?|found|finds?|valid(a|ou|ated|ates)|aprov(a|ou)|approved?|verified|certified|shows?|showed|detects?|reveal\w*|says?|said|concludes?)")
_MARCA = r"promo[ -]?audit"
INSTITUCIONAL_PADRAO = rf"\b{_MARCA}\b( ai)?(?! nao\b(?! (so|apenas|somente)\b))(?! does not\b)[^.;\n]{{0,40}}?\b(?<!\bnao ){_VERBO}\b|\b(segundo|conforme|de acordo com|para|according to|per) (o )?{_MARCA}\b|\b(segundo|conforme|de acordo com|pel[oa]|per|according to) (o |a |the )?(analise|conta|calculo|apuracao|auditoria|relatorio|exame|avaliacao|analysis|report) (tecnic[oa] |oficial )?(d[oe]|by) {_MARCA}\b|\b{_MARCA}\b( ai)? ?:[^.;\n]{{0,60}}\b(irregular\w*|errad[oa]s?|incorret\w*|invalid[oa]s?|nul[oa]|wrong|irregular)\b|\b(conclusao|veredito|parecer|laudo|resultado|sentenca|decisao) (oficial )?d[oe] {_MARCA}\b|\bselo (oficial |de aprovacao )?(d[oe]|by) {_MARCA}\b|\b(verified|certified|approved|confirmed|validated|proven) by {_MARCA}\b|\brelatorio (oficial |emitido |assinado )+(d[oe]|pel[oa]) {_MARCA}\b|\b(comprovad|validad|aprovad|verificad|confirmad|concluid|reprovad|atestad|provad|certificad|detectad|demonstrad)[oa]s? (pel[oa]|por|com o) {_MARCA}\b|\b{_MARCA}\'?s (conclusion|verdict|finding|ruling)"
# Sujeito e verbo afastados na mesma frase ("O PromoAudit, ferramenta independente de auditoria, comprovou"). Não conta quando o verbo tem
# outro sujeito logo antes ("a loja confirmou"), vem negado ou está no infinitivo ou no particípio.
LONGE_MARCA_PADRAO = rf"\b{_MARCA}\b( ai)?"
LONGE_VERBO_PADRAO = rf"\b{_VERBO}\b"
LONGE_OUTRO_PADRAO = (r"(\b(lojas?|empresas?|promotoras?|redes?|mandatarias?|regulamentos?|caixa|secretaria|orgaos?|procon|spa|sac|ouvidoria|atendentes?|gerentes?|ganhador\w*|contemplad\w*|clientes?|advogad\w*|pessoas?|ela|ele|elas|eles|eu|voce|quem|ninguem|documentos?|lista|ata|site|anuncio|store|company|they|he|she|i|you)( [a-z]+)?"
                      r"|\b(nao|nunca|jamais|nem|not|never|para|de|sem|pode|podem|poder|to|can|a|ao|por|que eu|se)) $")
LONGE_FORMA_PADRAO = r"(ar|er|ir|ad[oa]s?|id[oa]s?|cao|coes|ando|endo|indo|or|ores|oras?)$"
LONGE_PASSIVA_PADRAO = rf"\b(comprovad|validad|aprovad|verificad|confirmad|concluid|reprovad|atestad|provad|certificad|detectad|demonstrad|proven|verified|confirmed|certified|approved)([oa]s?)?\b((?!\b(pel[oa]s?|by|[a-z]+(ad|id|eit)[oa]s?)\b)[^.;]){{0,120}}\b(pel[oa]|by) ([a-z]+ ){{0,3}}{_MARCA}\b"
FRASE_PADRAO = r"(?<=[a-z0-9)]{3})[.](?=\s|$)|[;!?](?=\s|$)"
LONGE_MARCA, LONGE_VERBO, LONGE_OUTRO, LONGE_FORMA, LONGE_PASSIVA, FRASE = (re.compile(p) for p in (LONGE_MARCA_PADRAO, LONGE_VERBO_PADRAO, LONGE_OUTRO_PADRAO, LONGE_FORMA_PADRAO, LONGE_PASSIVA_PADRAO, FRASE_PADRAO))
JANELA = 160
USEI = re.compile(rf"\b(usei|utilizei|rodei|usando|utilizando|i used|using) (o )?{_MARCA}( ai)?\b")
ACUSACAO, INOCENTES, INSTITUCIONAL = (re.compile(p) for p in (ACUSACAO_PADRAO, INOCENTES_PADRAO, INSTITUCIONAL_PADRAO))
ROTULO, GENERICO = re.compile(ROTULO_PADRAO), re.compile(rf"\b{_GENERICO}\b")
NORMATIVO_PADRAO = r"\b(proib\w*|ved\w*|preve\w*|diz(em)? que|desclassifica\w*|pun\w*|exclu\w*)\b"
DITO_DE_PADRAO = rf"\b(e|eh|sao|foi|foram|era|eram|seria) (um |uma |uns |umas |muito |tao )?{ROTULO_BRANDO}\b"
NORMATIVO, DITO_DE = re.compile(NORMATIVO_PADRAO), re.compile(DITO_DE_PADRAO)
NORMA, CONTRADIZ, PRATICOU = (re.compile(p) for p in (NORMA_PADRAO, CONTRADIZ_PADRAO, PRATICOU_PADRAO))
FORTES = re.compile(r"(fraud(e|es|ou|aram|ulent\w+|ador\w*)|golp(e|es|ista|istas)|estelionat\w+|roub(o|ou|aram|ado)|ladr(ao|oes)|crimes?|criminos\w+|trapac(a|as|eiro\w*)|corrup(to|cao)|quadrilha|falcatrua|manipul(ado|ada|ou|aram|acao)|enganaram|enganou|mentira|mentiu|scam|rigged|stole)")

AVESSO = re.compile("|".join(x[::-1] for x in "fraude fraudou fraudaram golpista golpistas estelionato roubou roubaram ladrao ladroes criminoso criminosa quadrilha".split()))

CPF = re.compile(rf"(?<!\d)\d{{3}}[\W_]{{0,3}}\d{{3}}[\W_]{{0,3}}\d{{3}}[\W_]{{0,3}}\d{{2}}(?!\d)|(?<!\d)\d(?:[\W_]{{1,2}}\d){{10}}(?!\d)")
CPF_FORMA = re.compile(r"\d{3}([. /_\-])\d{3}\1\d{3}[\-. /_]\d{2}|\d{3}[. ]\d{3}[. ]\d{3}[- ]?\d{2}|\d{9}-\d{2}")
CPF_PARCIAL = re.compile(r"(?<![\d*xX])[*xX•]{3}[. ]?\d{3}[. ]?\d{3}[- ]?[*xX•]{2}(?![\d*xX])|(?<!\d)\d{3}[. ]\d{3}[. ][*xX•]{3}-?(?:[*xX•]{2}|\d{2})")
_N = "(?:zero|um|uma|dois|duas|tres|quatro|cinco|seis|meia|sete|oito|nove|one|two|three|four|five|six|seven|eight|nine)"
CPF_EXTENSO = re.compile(rf"\b{_N}(?:[\s,.;/-]{{1,3}}(?:(?:ponto|traco|e)[\s,.;/-]{{1,3}})?{_N}){{10}}\b")
ARROBA = re.compile(r"@|[(\[{]\s?(?:a\s?t|a(?=[)\]}]\w)|arroba|@)\s?[)\]}]|\s(?:arroba|AT)\s", re.I)
EMAIL = re.compile(r"[\w.+-]{1,64}\s?(?:[(\[{]\s?(?:a\s?t|a(?=[)\]}]\w)|arroba|@)\s?[)\]}]|@|\s?(?:arroba|at)\s)\s?[\w-]{1,60}(?:\.[A-Za-z]\w{0,30}|\s?\.\s?(?:com|net|org|br)\b|\s?(?:[(\[{]\s?(?:d\s?o\s?t|ponto|\.)\s?[)\]}]|\s(?:ponto|dot)\s)\s?[A-Za-z]\w{0,30}){1,5}", re.I)
_DDD = r"(?:1[1-9]|2[12478]|3[1-578]|4[1-9]|5[1345]|6[1-9]|7[134579]|8[1-9]|9[1-9])"
TELEFONE = re.compile(rf"(?<!\d)(?:\+?55[\s.-]?)?\(?\d{{2}}\)?[\s.-]?(?:9[\s.-]?)?\d{{4}}[-\s.]\d{{4}}(?!\d)(?! \d{{4}})|\(\d{{2}}\)[\s.-]?9?\d{{8}}(?!\d)|\+55[\s.-]?\d{{2}}[\s.-]?\d{{8,9}}(?!\d)|(?<![\d.,/-]){_DDD}[\s.-]?9\d{{8}}(?!\d)"
                      r"|(?i:\b(?:tel|fone|telefone|cel|celular|whats\w*|zap|ligue|phone)\b)[^\w\n]{0,4}(?:(?i:é|n[ºo°]?|número|para|is)\W{0,3})?\d{8,13}(?!\d)")
NAO_E_TELEFONE = re.compile(r"(?i)\b(protocolo|processo|pedido|nota|chave|c[oó]digo|cupom|cupons|bilhetes?|s[eé]rie|n[uú]meros?|certificado|cnpj|cep|nf-?e?)\b[^\n]{0,14}\Z")
DOCUMENTO = re.compile(r"(?i:\b(?:rg|identidade|cnh|passaporte)\b)[^\d\n]{0,12}\d(?:[\s.\-]?[\dXx]){6,11}")
CARTAO = re.compile(r"(?<!\d)(?<!\d[ -])\d{4}([ -]?)\d{4}\1\d{4}\1\d{4}(?![ -]?\d)")
_PES = r"(?:ganhador(?:a|es|as|\(a\))?|contemplad[oa]s?(?:\(a\))?|vencedor(?:a|es|as)?|winners?)"
_ADJ = r"(?:sortead[oa]s?|premiad[oa]s?)"
PAPEL = re.compile(rf"(?i:\b(?P<p>{_PES}|{_ADJ}))(?![a-z])")
_LIGA = r"(?:[ \t]|[:|\-–—,\"'“”*(]|(?i:\b(?:foi|foram|é|era|was|is|were|a|o|sr\.?|sra\.?|dr\.?|dra\.?|dona|seu|senhora?|chama-se|se chama|nome|named|d[aeo]s? [\wº°]{1,15}|d[aeo]s? \dº [\w]{1,12})(?![a-zà-ÿ])))*"
_PAL = r"(?:[A-ZÀ-Ý][a-zà-ÿ]+|[A-ZÀ-Ý]{2,})"
_INI = r"[A-ZÀ-Ý]\."  # J. Souza
_NOME = rf"((?:{_PAL}|{_INI})(?:[ \t]+(?:(?i:d[aeo]s?|e)[ \t]+)?(?:{_PAL}|{_INI})){{0,4}}[ \t]+(?:(?i:d[aeo]s?|e)[ \t]+)?{_PAL})"
NOME_DEPOIS = re.compile(_LIGA + _NOME)
GANHOU = re.compile(r"(?i:\b(?:ganhou|venceu|won|levou (?:o|a|um|uma) |(?:foi|é|was)\s+(?:[oa]\s+|the\s+)?(?:ganhador|sortead|contemplad|vencedor|premiad|winner)))")
NOME_ANTES = re.compile(_NOME + r"[ \t,|\"'“”*]+$")
PREMIO_PARA = re.compile(r"(?i:\b(?:pr[eê]mio|carro|ve[ií]culo|moto|casa|sorteio|prize|car)\b[^.;\n]{0,40}?\b(?:para|pra|ao|à|to|com|de)\s+(?:o |a |sr\.? |sra\.? |dona )?)" + _NOME)
PRENOMES = ("adriana adriano alessandra alexandre aline amanda ana anderson andre andrea andressa angela antonia antonio arthur beatriz benedito bernardo bianca breno bruna bruno caio camila carla carlos carolina cassia cecilia celia cesar claudia claudio "
            "cleber cristiane cristina daiane daniel daniela danilo davi debora denise diego edson eduarda eduardo elaine eliane elisa emerson erica erick evandro fabiana fabio felipe fernanda fernando flavia flavio francisca francisco gabriel gabriela geraldo "
            "gilberto giovana giovanna guilherme gustavo heitor helena henrique hugo igor isabel isabela ivan jaqueline jefferson jessica joana joao joaquim jorge jose josefa juliana julio karina karla katia larissa laura leandro leonardo leticia lorena lucas lucia luciana "
            "luciano luis luiz luiza luzia manoel manuel marcela marcelo marcia marcio marcos maria mariana marlene marta mateus matheus mauricio mauro michele miguel monica murilo natalia nathalia nelson nicolas otavio patricia paula paulo pedro priscila rafael "
            "rafaela raimundo raquel rebeca regina renan renata renato ricardo rita roberta roberto rodrigo rogerio rosana rosangela rosemary samuel sandra sebastiao sergio silvana silvia simone sonia suely tatiana tereza thais thiago tiago valdir valeria vanessa "
            "vicente vinicius viviane wagner wellington wesley william yasmin john mary james robert michael david")
SOBRENOMES = ("silva santos souza sousa oliveira pereira ferreira rodrigues almeida nascimento alves carvalho araujo ribeiro gomes martins barbosa rocha dias moreira nunes mendes cardoso teixeira correia correa cavalcanti cavalcante monteiro freitas "
              "barros pinto moura azevedo batista fernandes goncalves soares lopes vieira machado marques ramos reis sena ximenes siqueira farias peixoto queiroz nogueira guimaraes borges bezerra assis brito coelho fonseca melo mello miranda "
              "macedo medeiros pacheco rezende resende sampaio tavares toledo vasconcelos viana xavier andrade amaral camargo chaves cunha duarte figueiredo leite magalhaes matos neves nobrega novaes padilha paiva prado sales trindade valente vargas veiga smith johnson").split()
_PRE = "(?:" + "|".join(PRENOMES.split()) + ")"
_LIGA_P = r"(?:[^\w\n]|\b(?:foi|foram|e|era|was|is|were|a|o|sra?|dra?|dona|seu|senhora?|chama-se|se chama|nome|named|d[aeo]s? [a-z0-9]{1,15}|d[aeo]s? [0-9]o [a-z]{1,12})\b)*"
MINUSCULO_DEPOIS = re.compile(rf"\b(?:{_PES}|{_ADJ})(?![a-z])" + _LIGA_P + rf"\b(?<!sao )({_PRE})\b")
_LIGA_S = r"(?:[^\w\n]|\b(?:foi|foram|e|era|was|is|a|o|sra?|dra?|dona|seu|senhora?|chama-se|se chama|nome)\b)*"
_NAO_P = r"(?!(?:em|no|na|nos|nas|que|por|pela|pelo|pelas|pelos|com|para|pra|ao|aos|nao|ja|mora|reside|recebeu|retirou|avisado|avisada|escolhido|escolhida|sorteado|sorteada|anunciado|anunciada|divulgado|divulgada|definido|definida|loja|posto|rua|avenida|cidade|bairro|shopping|supermercado)\b)"
SOBRENOME_DEPOIS = re.compile(rf"\b{_PES}(?![a-z])" + _LIGA_S + rf"\b((?:{_NAO_P}[a-z]{{2,}} (?:d[aeo]s? )?){{1,4}}(?:{'|'.join(SOBRENOMES)}))\b")
MINUSCULO_ANTES = re.compile(rf"\b(?<!sao )({_PRE})(?: (?:d[aeo]s? |e )?[a-z]{{2,}}){{0,4}}[ ,]+(?:ganhou|venceu|won|levou (?:o|a|um|uma) |(?:foi|e|was) (?:[oa] |the )?(?:ganhador|sortead|contemplad|vencedor|premiad|winner))")
NAO_E_NOME = set("sao natal pascoa carnaval verao inverno primavera dia dias maes pais mae pai criancas crianca namorados ano novo aniversario encantado premiado premiada premiados premiadas show festival semana mes bahia pernambuco ceara curitiba salvador recife fortaleza brasilia belo horizonte porto alegre janeiro cliente consumidor consumidora participante pessoa sac procon caixa primeiro segundo terceiro quarto quinto primeira segunda lugar premio numero serie loteria federal cupom final regulamento nacional grupo kit loja lojas empresa rede supermercado supermercados shopping promocao campanha "
                 "caixa brasil ltda sa vale compra compras viagem carro moto casa ouro super mercado mercados posto farmacia smart tv rio grande sul norte parana santa catarina minas gerais espirito santo mato grosso estados cidade fundo valor data item ata galaxy iphone honda fiat toyota volkswagen chevrolet samsung o a os as".split())
OFICIAIS_URL = (".gov.br", ".jus.br", ".mp.br", ".leg.br")
OFICIAIS_FALSOS = re.compile(r"(?i)//(?:[\w-]+\.)*(?:fraude|golpe|roubo|crime)[\w-]*\.(?:gov|jus|leg|mp)\.br")
# Palavra colada dentro do nome do servidor (acmegolpista.gov.br). Sem as curtas, que aparecem por acaso em nome de cidade.
SERVIDOR_ACUSA_PADRAO = r"(golpist\w*|estelionat\w*|ladr(ao|oes|a)$|criminos\w*|trapac\w*|corrupt\w*|corrupcao|quadrilha\w*|falcatrua\w*|fraudador\w*|vigarist\w*|desonest\w*|mentiros\w*)"
SERVIDOR_TEMA_PADRAO = r"(combate|contra|anti|prevencao|denuncia|denuncie|disque)(a|ao|de|da|do)?(corrupcao|estelionato)"
SERVIDOR_ACUSA, SERVIDOR_TEMA = re.compile(SERVIDOR_ACUSA_PADRAO), re.compile(SERVIDOR_TEMA_PADRAO)
TEMA_PADRAO = (r"\b((prevencao|combate|denunci\w*|alertas?|cuidado|aviso|orientac\w*|dicas?|evit\w*|proteja|canal|sobre|perguntas?)( (a|ao|aos|as|de|do|da|contra|se|sua)){0,2} (fraudes?|golpes?|crimes?|estelionato|corrupcao)"
               r"|(fraudes?|golpes?|crimes?) (em (sorteios?|promocoes|premios|compras|nome|loterias)|contra (a|o)s? (consumidor(es)?|clientes?|cidada(o|os)|idosos?|participantes?|publico|economia popular|aposentados?|contribuintes?)|na (internet|web)|bancari\w*|digita\w*|virtua\w*|cibernetic\w*|eletronic\w*))\b")
TEMA = re.compile(TEMA_PADRAO)
# Página oficial de orientação só tem estas palavras no endereço. Sobrou outra (nome de empresa, por exemplo), o tema não é desculpa.
PALAVRAS_DE_PAGINA = set("a ao aos as o os e em de do da dos das no na nos nas com por para se sua seu que como qual quais sobre contra um uma pt br en es www gov index html htm php aspx jsp pdf node page pagina paginas id utm source q busca search view "
                         "acesso informacao informacoes acoes programas assunto assuntos noticia noticias servico servicos central conteudo conteudos publicacao publicacoes cartilha cartilhas guia guias manual manuais campanha campanhas orientacao orientacoes dica dicas alerta alertas aviso avisos cuidado cuidados evite evitar saiba veja conheca entenda identifique identificar denuncie denuncia denuncias denunciar canal canais atendimento perguntas frequentes duvidas faq "
                         "prevencao combate protecao proteja seguranca publica publico cidadao cidada cidadania consumidor consumidores cliente clientes idoso idosos participante participantes internet web online digital digitais virtual virtuais eletronico eletronicos eletronica cibernetico ciberneticos bancario bancarios financeiro financeiros "
                         "fazenda economia cgu tcu cnj justica ministerio ministerios secretaria secretarias senacon seae spa secap receita federal policia pf mj mf bcb anpd anatel procon caixa loteria loterias loterico aposta apostas premio premios premiacao sorteio sorteios promocao promocoes comercial comerciais concurso concursos regulacao fiscalizacao legislacao lei leis norma normas portaria portarias decreto composicao orgaos orgao "
                         "janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro brasil nacional estadual municipal".split())
QUEM_FEZ_PADRAO = r"\b(comet\w*|pratic\w*|aplic(ou|a|aram)|fez|fizeram|deu|deram|envolvid\w*|culpad\w*|condenad\w*|empresa|loja|promotora|rede)\b"
SOLTAS = re.compile(r"(?<![a-z0-9@$!])(?:[a-z0-9@$!][\W_]{1,3}(?=[a-z0-9@$!](?![a-z0-9@$!]))){3,60}[a-z0-9@$!](?![a-z0-9@$!])")
URL = re.compile(r"\b(?:https?://|www\.)[^\s<>\"'“”]+", re.I)


BASE64 = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{12,400}={0,2}(?![A-Za-z0-9+/=])")
INTERCALADA = re.compile(r"(?<![a-z0-9])(?:[a-z][0-9]){3,20}[a-z](?![a-z0-9])")
CAMELO = re.compile(r"(?<=[a-zà-öø-ÿ])(?=[A-ZÀ-ÖØ-Ý])|(?<=[A-ZÀ-ÖØ-Ý])(?=[A-ZÀ-ÖØ-Ý][a-zà-öø-ÿ])")
BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")
MAXIMO = 200_000


def _sem_invisivel(t):
    return "".join(c for c in t if unicodedata.category(c) not in ("Cf", "Cc", "Co") or c in "\n\t\r")


@lru_cache(64)
def plano(t):
    """Minúsculas, sem acento, sem invisíveis e com letras parecidas trocadas pelas latinas."""
    t = unicodedata.normalize("NFKD", _sem_invisivel(str(t)).translate(_TAB).lower().translate(_TAB))
    return "".join(c for c in t if not unicodedata.combining(c)).lower().translate(_TAB)


@lru_cache(64)
def abrir(t):
    """O texto e o que ele vira quando um navegador ou leitor o decodifica (%2E, &#46;, etiqueta, dígito de outra escrita)."""
    lim = lambda x: unicodedata.normalize("NFKC", _sem_invisivel(x).translate(_DIG)).translate(_DIG)
    t = re.sub(r"(.)\1{60,}", lambda m: m[1] * 60, str(t))
    vistos = [lim(t)]
    for _ in range(4):
        n = lim(html.unescape(unquote(vistos[-1])))
        if n == vistos[-1]:
            break
        vistos.append(n)
    ult = vistos[-1]
    for m in BASE64.findall(ult)[:50]:  # palavra escondida em base64
        try:
            d = base64.b64decode(m + "=" * (-len(m) % 4), validate=True).decode("utf-8")
        except (binascii.Error, ValueError):
            continue
        if d.isprintable() and re.search(r"[A-Za-z]{3}", d):
            vistos.append(d)
    sem = re.sub(r"<!--.{0,300}?-->|</?[A-Za-z][^<>]{0,300}>|&#?\w{1,31};", "", ult)
    return tuple(vistos if sem == ult else vistos + [sem])


def cpf_valido(t):
    d = [int(c) for c in re.sub(r"\D", "", t)]
    if len(d) != 11 or len(set(d)) == 1:
        return False
    return all(d[n] == (sum(a * b for a, b in zip(d, range(n + 1, 1, -1))) * 10 % 11) % 10 for n in (9, 10))


@lru_cache(64)
def leituras(texto):
    """Maneiras como alguém leria o texto: direto, com números no lugar de letras e com a palavra partida."""
    r, leet = [], lambda v: re.sub(r"[\w@$!|]*[\w@$|]", lambda m: m[0].translate(_LEET) if re.search("[a-z]", m[0]) else m[0], v)
    for t in abrir(texto):
        p = plano(t)
        partes = " ".join(plano(CAMELO.sub(" ", t)).split("_"))  # Acme_e_ladra, #AcmeLadra
        partes = [partes, re.sub(r"(?<=[a-z])\d{1,3}(?=[a-z])", " ", partes)]
        junto = re.sub(r"(?<=[a-z0-9@$!])[^\w\s@$!,;:()]{1,8}(?=[a-z0-9@$!])|(?<=[a-z])_{1,8}(?=[a-z])", "", p)
        junto = re.sub(r"(?<=[a-z])-[ \t]{0,8}\n\s{0,8}(?=[a-z])", "", junto)
        solto = SOLTAS.sub(lambda m: re.sub(r"[^a-z0-9@$!]", "", m[0]), p)
        base = [p, junto, solto] + ([INTERCALADA.sub(lambda m: re.sub("[0-9]", "", m[0]), p)] if INTERCALADA.search(p) else [])
        r += base + [leet(v) for v in base]
        r += [re.sub(r"([a-z])\1{2,}", r"\1", v) for v in (p, junto)]
        r += [x for v in partes for x in (v, leet(v))]
    return tuple(dict.fromkeys(r))


def _oficial(url):
    try:
        u = urlsplit(url if "://" in url else "https://" + url)
        h = (u.hostname or "").rstrip(".").lower()
    except ValueError:
        return False
    return not u.username and h.isascii() and any(h.endswith(s) for s in OFICIAIS_URL)


def _so_o_caminho(m):
    """Endereço oficial também é texto, do servidor ao caminho, e pode acusar; tema de página ('fraude em sorteios') não conta."""
    if not _oficial(m[0]):
        return m[0]
    servidor = re.match(r"(?:https?://)?([^/?#]*)", m[0], re.I)
    casa = plano(re.sub(r"(?i)(^www\.|:\d+$|(\.(gov|jus|mp|leg))?\.br\.?$)", "", servidor[1]))
    colado = [x for x in re.split(r"[-_.]+", casa) if SERVIDOR_ACUSA.search(x) and not SERVIDOR_TEMA.fullmatch(x)]
    casa = re.sub(r"[-_.:@]+", " ", casa + " " + " ".join(SERVIDOR_ACUSA.search(x)[0] for x in colado))
    r = re.sub(r"[-_/+.?=&#%]+", " ", plano(unquote(unquote(m[0][servidor.end():]))))
    limpo = TEMA.sub(" ", r)
    sobra = [p for p in re.findall(r"[^\W_]+", limpo) if p not in PALAVRAS_DE_PAGINA and not re.fullmatch(r"\d{1,8}", p)]
    return " . " + TEMA.sub(" ", casa) + " . " + (r if sobra or re.search(QUEM_FEZ_PADRAO, r) else limpo) + " . "


def _tirar_ressalvas(v):
    """Remove só a ressalva que a própria frase não desmente."""
    def frase(m):
        a = max(v.rfind(x, 0, m.start()) for x in ".;\n!?") + 1
        fins = [k for k in (v.find(x, m.end()) for x in ".;\n!?") if k >= 0]
        return v[a:m.start()], v[m.end():min(fins, default=len(v))][:400]
    v2 = INOCENTES.sub(lambda m: m[0] if CONTRADIZ.search(frase(m)[1]) or ROTULO.search(m[0]) else " . ", v)
    v = v2
    return NORMA.sub(lambda m: " . " if _norma_geral(m[0], *frase(m)) else m[0], v)


def _norma_geral(trecho, antes, depois):
    """A cláusula fala de fraude em geral? Nome de alguém, rótulo ou "é ilegal" dito de um sujeito mostram que não."""
    if PRATICOU.search(antes + " " + depois) or ROTULO.search(trecho):
        return False
    m = NORMATIVO.search(trecho)
    if m and ACUSACAO.search(trecho[:m.start()]):
        return False
    meio = trecho[m.end():] if m else trecho
    if m and m[0].endswith("que") and DITO_DE.search(meio) and not GENERICO.search(meio[:DITO_DE.search(meio).start()]):
        return False
    soltas = [p for p in re.findall(r"[^\W\d_]+", GENERICO.sub(" ", NORMATIVO.sub(" ", meio))) if p not in PALAVRAS_DE_NORMA]
    alvo = re.match(r"\w* (?:d[aeo]s?|n[ao]s?|pel[ao]s?) (?:(?:uma?|ess[ea]|est[ea]|sua?) )?([a-z]+)", depois)
    return not soltas and not (alvo and alvo[1] not in PALAVRAS_DE_NORMA and not GENERICO.fullmatch(alvo[1]))


def acusacao(texto):
    """Primeira palavra acusatória, ou None. Ressalva honesta ('não há indício de fraude') não conta.

    Endereço de órgão oficial não conta; o de qualquer outro site conta, porque ele é lido como texto.
    """
    falso = OFICIAIS_FALSOS.search(str(texto))
    if falso:
        return falso[0][2:]
    texto = URL.sub(_so_o_caminho, str(texto))
    for v in leituras(texto):
        limpo = _tirar_ressalvas(v)
        m = ACUSACAO.search(limpo)
        if m:
            return m[0].strip()
        ps = re.findall(r"[a-z]+", limpo)
        for i in range(len(ps)):
            j = ps[i]
            for k in range(1, 4):
                if i + k >= len(ps) or len(j) + len(ps[i + k]) > 16:
                    break
                j += ps[i + k]
                if FORTES.fullmatch(j):
                    return j
            if len(ps[i]) >= 6 and AVESSO.fullmatch(ps[i]):
                return ps[i][::-1]
        for m in SOLTAS.finditer(v):
            m = FORTES.search(re.sub(r"[^a-z]", "", m[0].translate(_LEET)))
            if m:
                return m[0]
        for url in URL.findall(v):
            m = FORTES.search(re.sub(r"[^a-z]", "", url[:2000]))
            if m:
                return m[0]
    return None


def institucional(texto):
    """Linha a linha, parágrafo a parágrafo (quebra de linha não separa sujeito de verbo) e, com distância, dentro da frase."""
    for v in leituras(texto):
        if not re.search(r"promo.{0,3}audit", v):
            continue
        ps = re.split(r"\n\s*\n|\n(?=\s*(?:[-*#>|+•]|\d{1,3}[.)] ))", re.sub(r"\r\n?|[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]", "\n", v))
        for l in dict.fromkeys([*v.splitlines(), *ps]):
            l = _corrido(l)
            if INSTITUCIONAL.search(l) or _longe(l):
                return True
        if COLADO.search(re.sub(r"[-•+]+(?=\s)|\s+", " ", _corrido(v)).replace("  ", " ")):  # partida por linha em branco ou marcador de lista
            return True
    return False


COLADO = re.compile(rf"\b{_MARCA}\b( ai)?[ ,:]{{1,4}}{_VERBO}\b")


def _corrido(t):
    return USEI.sub(" . ", re.sub(r"\s+", " ", re.sub(r"[*_`|\"“”#>~]+", " ", t)))


def _longe(l):
    for f in FRASE.split(l):
        if f and LONGE_PASSIVA.search(f):
            return True
        for m in LONGE_MARCA.finditer(f or ""):
            fim = f[m.end():m.end() + JANELA]
            if re.match(r" (nao|does not|did not) (?!so |apenas |somente |only )", fim):
                continue
            for x in LONGE_VERBO.finditer(fim):
                if not LONGE_FORMA.search(x[0]) and not LONGE_OUTRO.search(fim[:x.start()]):
                    return True
    return False


def alfabetos_misturados(texto):
    """Palavra com letra de outro alfabeto, ou sinal que inverte a ordem de leitura. Aqui isso só serve para enganar filtro ou leitor."""
    if BIDI.search(str(texto)) or BIDI.search(html.unescape(str(texto))):
        return "sinal que inverte a leitura"
    for p in re.findall(r"\w+", unicodedata.normalize("NFKD", _sem_invisivel(str(texto)))):
        if p.isascii():
            continue
        letras = {"L" if unicodedata.name(c, "").startswith("LATIN") else "X" for c in p if c.isalpha() and "ORDINAL" not in unicodedata.name(c, "")}
        if len(letras) > 1 or ("X" in letras and len(p) > 1):
            return p[:40]
    return None


def _tem_cpf(t):
    if CPF_PARCIAL.search(t) or CPF_EXTENSO.search(plano(t)):
        return True
    trocado = t
    for letras, n in (("oO", "0"), ("lI", "1"), ("sS", "5"), ("bB", "8")):
        trocado = re.sub(rf"(?<=[\d.\-/])[{letras}](?=[\d.\-/]|\W|$)", n, trocado)
    for v in {t, trocado}:
        i = 0
        while m := CPF.search(v, i):
            if cpf_valido(m[0]) or CPF_FORMA.fullmatch(m[0]):
                return True
            i = m.start() + 1
        if re.search(r"(?i)\bcpf\b[^\d\n]{0,15}\d(?:[^\da-z\n]{0,3}\d){10}(?!\d)", v):
            return True
    return False


def _luhn(t):
    d = [int(c) for c in re.sub(r"\D", "", t)][::-1]
    return sum(x if i % 2 == 0 else (2 * x - 9 if x > 4 else 2 * x) for i, x in enumerate(d)) % 10 == 0


def _emails(t):
    """Olha só em volta de cada arroba, para o custo crescer com o texto, não com o quadrado dele."""
    for m in ARROBA.finditer(t):
        for e in EMAIL.finditer(t, max(0, m.start() - 70), min(len(t), m.end() + 220)):
            if e.end() > m.start():  # o endereço desta arroba, não o de uma anterior que caiu na mesma janela
                yield e[0]
                break


def _telefones(t):
    for m in TELEFONE.finditer(t):
        if not NAO_E_TELEFONE.search(t[max(0, m.start() - 40):m.start()]) or m[0][0] in "(+":
            yield m[0]


def _e_nome(n):
    ps = [plano(p) for p in n.split()]
    ps = [p for p in ps if p not in ("a", "o", "os", "as", "e", "da", "de", "do", "das", "dos")]
    return bool(ps) and not any(p in NAO_E_NOME for p in ps)


def _nomes(t):
    for m in PAPEL.finditer(t):
        n = NOME_DEPOIS.match(t, m.end(), min(len(t), m.end() + 200))
        if n and _e_nome(n[1]) and (re.fullmatch(_PES, m["p"], re.I) or plano(n[1].split()[0]) in PRENOMES.split()):
            yield n[1]
    for m in GANHOU.finditer(t):
        ini = max(0, m.start() - 160)
        n = NOME_ANTES.search(t[ini:m.start()])
        if n and _e_nome(n[1]):
            yield n[1]
    for m in PREMIO_PARA.finditer(t):
        if plano(m[1].split()[0]) in PRENOMES.split():
            yield m[1]
    p = plano(t)
    for regra in (MINUSCULO_DEPOIS, MINUSCULO_ANTES, SOBRENOME_DEPOIS):
        for m in regra.finditer(p):
            yield m[1]


def dados_pessoais(texto, liberados=()):
    """`liberados`: trechos que a pessoa confirmou não serem de um particular (marca, SAC da empresa).

    Solta o contato que o trecho traz, quando traz um só, e o nome escrito exatamente como no trecho. Palavra solta não libera nada,
    e CPF, documento e cartão nunca são liberados.
    """
    vs, r = abrir(str(texto)), []
    if any(map(_tem_cpf, vs)):
        r.append("CPF")
    if any(DOCUMENTO.search(v) for v in vs):
        r.append("documento")
    if any(_luhn(m[0]) for v in vs for m in CARTAO.finditer(v)):
        r.append("cartão")
    chave = lambda x: re.sub(r"[^a-z0-9@]", "", plano(x))
    lib = [str(x).strip() for x in liberados or () if len(chave(x)) >= 6]
    for nome, acha in (("e-mail", _emails), ("telefone", _telefones)):
        soltos = set()
        for x in lib:  # um trecho solta o contato que ele traz, e só se trouxer um
            c = {chave(y) for y in acha(x)}
            soltos |= c if len(c) == 1 else set()
        if any(chave(x) not in soltos for v in vs for x in acha(v)):
            r.append(nome)
    if lib:  # nome: sai do texto o trecho exato, inteiro, antes de procurar
        ex = re.compile("|".join(rf"(?<!\w){re.escape(x)}(?!\w)" for x in sorted(lib, key=len, reverse=True)), re.I)
        vs = tuple(ex.sub(" . ", v) for v in vs)
    if any(True for v in vs for _ in _nomes(v)):
        r.append("nome de ganhador")
    return r


def textos(x):
    """Todas as cadeias de um objeto, em ordem, sem hash. Nada escapa por estar em campo inesperado."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            if not (k == "sha256" and re.fullmatch(r"[0-9a-f]{64}", str(v))):
                yield from textos(v)
    elif isinstance(x, (list, tuple, set, frozenset)):
        for v in x:
            yield from textos(v)
    elif x is not None and not isinstance(x, bool):
        yield str(x)


def _valores(x):
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, (list, tuple, set, frozenset)):
        return [y for v in x for y in _valores(v)]
    return [] if x is None or isinstance(x, bool) else [str(x)]


def embargado(texto, caminho=None):
    """Confere termos de um arquivo privado (PROMOAUDIT_EMBARGO), um por linha. Sem arquivo configurado, devolve None: não conferiu."""
    caminho = caminho or os.environ.get("PROMOAUDIT_EMBARGO")
    if not caminho:
        return None
    junto = lambda t: re.sub(r"[^a-z0-9]", "", plano(t))
    termos = [t for t in (junto(l.split("#")[0]) for l in Path(caminho).read_text(encoding="utf-8").splitlines()) if t]
    if not termos:
        raise ValueError("lista de embargo vazia")
    alvos = {junto(v) for v in abrir(texto)}
    return any(t in a for t in termos for a in alvos)


def bloqueios(objeto, liberados=()):
    """Motivos para o texto não sair. Lista vazia quer dizer que nenhum padrão conhecido foi achado."""
    lib = [*liberados]
    if isinstance(objeto, dict) and "liberados" in objeto:
        extra = objeto["liberados"] or []
        if not isinstance(extra, list) or any(not isinstance(x, str) for x in extra):
            raise ValueError("liberados deve ser uma lista de textos")
        lib, objeto = lib + extra, {k: v for k, v in objeto.items() if k != "liberados"}
    t, vals = list(textos(objeto)), " ".join(_valores(objeto))
    if sum(map(len, t)) > MAXIMO:
        return [f"texto longo demais para conferir (limite de {MAXIMO // 1000} mil caracteres); divida em partes"]
    # junto e colado: frase partida entre campos ou itens de lista não escapa
    prosa, b = "\n".join(t), []
    a = acusacao(prosa) or acusacao(vals) or acusacao("\n".join(lib))
    if a:
        b.append(f"o texto acusa ('{a}'); descreva o que foi verificado")
    if institucional(prosa) or institucional(vals):
        b.append("a conclusão é sua: não a atribua ao PromoAudit")
    if embargado(prosa) or embargado(vals):
        b.append("trata de caso sob embargo, segundo a sua lista (PROMOAUDIT_EMBARGO)")
    m = alfabetos_misturados(prosa)
    if m:
        b.append(f"há palavra com letras de outro alfabeto ('{m}'); escreva de novo")
    pii = list(dict.fromkeys(dados_pessoais(prosa, lib) + [x for x in dados_pessoais(vals, lib) if x == "CPF"] + (["CPF"] if _tem_cpf("\n".join(lib)) else [])))
    fixos = ("CPF", "documento", "cartão")
    return b + [f"retire dado pessoal: {x}" + ("" if x in fixos else ". Se não for de um particular, a pessoa pode confirmar o trecho exato em 'liberados'") for x in pii]


def exigir(objeto, liberados=()):
    """Mesma conferência, para quem deve parar com erro."""
    b = bloqueios(objeto, liberados)
    if b:
        raise ValueError("; ".join(b))


def padroes_js():
    """Os mesmos padrões, para o portal. A igualdade é testada em tests/test_linguagem.py."""
    js = lambda p: re.sub(r"\(\?P<\w+>", "(", p)
    return {"parecidas": PARECIDAS, "digitos": DIGITOS, "leet": LEET, "acusacao": ACUSACAO_PADRAO, "inocentes": INOCENTES_PADRAO, "norma": NORMA_PADRAO, "contradiz": CONTRADIZ_PADRAO, "praticou": PRATICOU_PADRAO, "institucional": INSTITUCIONAL_PADRAO, "longe": [LONGE_MARCA_PADRAO, LONGE_VERBO_PADRAO, LONGE_OUTRO_PADRAO, LONGE_FORMA_PADRAO, LONGE_PASSIVA_PADRAO, FRASE_PADRAO, COLADO.pattern], "janela": JANELA, "paginas": sorted(PALAVRAS_DE_PAGINA), "entidades": html.entities.html5, "usei": USEI.pattern,
            "fortes": FORTES.pattern, "prenomes": PRENOMES, "minusculo_depois": js(MINUSCULO_DEPOIS.pattern), "minusculo_antes": js(MINUSCULO_ANTES.pattern), "sobrenome_depois": js(SOBRENOME_DEPOIS.pattern), "tema": TEMA_PADRAO, "quem_fez": QUEM_FEZ_PADRAO, "rotulo": ROTULO_PADRAO, "generico": GENERICO.pattern, "normativo": NORMATIVO_PADRAO, "dito_de": DITO_DE_PADRAO, "norma_palavras": sorted(PALAVRAS_DE_NORMA), "servidor_acusa": SERVIDOR_ACUSA_PADRAO, "servidor_tema": SERVIDOR_TEMA_PADRAO, "avesso": AVESSO.pattern, "cpf_extenso": CPF_EXTENSO.pattern, "nao_e_nome": sorted(NAO_E_NOME), "oficiais": list(OFICIAIS_URL)}
