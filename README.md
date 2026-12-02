# European Retail Prospecting

Aplicação local para encontrar possíveis revendedores do catálogo ZIP em Portugal, Espanha, Itália e França, com foco na coleção religiosa. Projeto novo em Python/Django, PostgreSQL e HTML/CSS/JavaScript, com painel exclusivamente escuro.

**Já instalou a versão anterior? Leia `ATUALIZACAO_GEOAPIFY.md` antes de substituir arquivos.**

## O que está implementado

- Mapa de lojas e busca por proximidade: localização solicitada por botão, escolha manual do ponto, lojas salvas ou novas lojas, distância em linha reta.
- Busca manual na Geoapify, com mapa de contornos e filtros sincronizados: país → província/distrito/departamento → cidade opcional. Deixar a cidade vazia pesquisa toda a área.
- Atalhos Religiosos, Outras linhas da empresa e Todo o catálogo, com categorias individuais editáveis. Religiosos vem selecionado e inclui brinquedos/pelúcias e presentes. Bebês é opcional.
- Resultados separados das lojas cadastradas: revisar e corrigir dados, aprovar ou descartar. Descartados não retornam como novos e podem ser recuperados.
- Avisos de e-mail, site, telefone, endereço, código postal e cidade ausentes. Informações ausentes não impedem a aprovação.
- Filtro Somente com e-mail desligado inicialmente, com chave visível nas listas. Filtrar não executa nova consulta na Geoapify.
- Possíveis duplicatas por nome normalizado, site ou e-mail, sempre na mesma cidade e país. Nada é mesclado automaticamente.
- Restrição original de unicidade de `source + external_id` quando ambos estão preenchidos. IDs do OSM incluem o tipo, por exemplo `node/123` e `way/123`, que são objetos diferentes.
- Lojas aprovadas começam como Não contatada. Demais opções: Contatada, Resposta positiva e Resposta negativa. Sem anotações e sem data de próximo contato.
- Excel das lojas salvas, respeitando os filtros de país, situação, pesquisa textual e e-mail. Exporta todos os resultados filtrados, não apenas a página visível.
- Oito modelos editáveis: e-mail e mensagem para copiar, em PT-PT, ES, IT e FR. Idioma inicial conforme o país, alterável na composição.
- Envio individual pelo Gmail com OAuth, revisão prévia, assunto/destinatário/texto editáveis e catálogo PDF opcional, desmarcado por padrão.
- Botão de copiar para envio fora do programa. Copiar não muda a situação da loja.
- Histórico de tentativas de e-mail: destinatário, texto, assunto, idioma, data, nome do anexo, confirmação/falha e ID retornado pelo Gmail.
- Um envio confirmado muda somente Não contatada para Contatada. Respostas já classificadas não são sobrescritas.
- Painel próprio, Django Admin e API de leitura autenticada em `/api/stores/`.

## 1. Preparar Ubuntu / WSL2

Use Python 3.12 ou superior e PostgreSQL local. Trabalhe em uma pasta do Ubuntu, por exemplo `~/projects/european-retail-prospecting`, e abra essa mesma pasta pelo PyCharm usando o interpretador WSL.

Instale os pré-requisitos, caso ainda não os tenha:

```bash
sudo apt update
sudo apt install python3-venv postgresql postgresql-client
sudo service postgresql start
```

Crie um usuário e um banco exclusivos deste projeto. Se esses nomes já existirem, use seus dados atuais ou escolha outros; não apague o banco existente.

```bash
sudo -u postgres createuser --pwprompt prospecting
sudo -u postgres createdb --owner=prospecting prospecting
```

O primeiro comando pede a senha do novo usuário. Guarde-a para a configuração seguinte.

## 2. Instalar

Extraia o ZIP e abra um terminal na pasta que contém `manage.py`. Execute:

```bash
bash instalar.sh
```

O instalador:

1. Cria `.venv` e instala as dependências com versões fixadas.
2. Pede a URL do PostgreSQL, com entrada oculta, e cria `.env` com uma chave aleatória. Não sobrescreve um `.env` existente.
3. Aplica as migrações e cria os oito textos-base, preservando modelos existentes.
4. Pede usuário e senha para entrar no painel local.

Formato da URL solicitada:

```text
postgresql://prospecting:SUA_SENHA@127.0.0.1:5432/prospecting
```

Se a senha tiver caracteres reservados de URL (`@`, `:`, `/`, `#`, `%`, etc.), codifique esses caracteres. Por exemplo, `@` vira `%40`. O arquivo `.env.example` é apenas uma referência, não contém credenciais reais.

Se já tiver um usuário do painel, pode interromper apenas a etapa `createsuperuser` e usar o existente. Para retomar manualmente uma instalação:

```bash
source .venv/bin/activate
python manage.py migrate
python manage.py seed_templates
python manage.py createsuperuser
```

No PyCharm, selecione o interpretador `.venv/bin/python` dentro do WSL. Use o terminal integrado para os comandos, inclusive na edição gratuita.

Configure a chave Geoapify (entrada oculta, preserva os demais valores do `.env`):

```bash
.venv/bin/python configurar_geoapify.py
```

## 3. Abrir o programa

```bash
bash iniciar.sh
```

No navegador do Windows, abra **http://127.0.0.1:8000**. Entre com o usuário criado. Use esse endereço, inclusive durante a conexão do Gmail. Mantenha o terminal aberto; `Ctrl+C` encerra o servidor.

O servidor escuta somente na interface local. `--insecure` no comando do Django serve os arquivos CSS/JS locais com `DEBUG=False`; não conecta o servidor à internet nem publica o projeto. Essa execução é destinada ao seu computador, não à hospedagem pública.

## 4. Primeiro uso

1. Em **Configurações**, informe seu nome, empresa e assinatura. Isso evita gerar textos com a apresentação em branco.
2. Carregue o catálogo PDF que deseja usar (até 10 MB). O catálogo enviado na conversa não é inserido automaticamente no banco.
3. Em **Modelos de mensagens**, ajuste os textos gerais. Os textos iniciais não inventam preços, certificações, condições comerciais nem direitos de distribuição.
4. Em **Buscar lojas**, escolha o país; aguarde as áreas carregarem; selecione uma área e, se quiser, uma cidade. Ajuste as categorias.
5. Clique em **Buscar lojas** e aguarde. O programa informa problemas de conexão, chave inválida, cota atingida e buscas parciais.
6. Revise os resultados. Corrija dados, confira endereços nas possíveis duplicatas e aprove apenas as lojas desejadas.
7. Abra uma loja salva e use **Preparar mensagem**. Revise e envie pelo Gmail, ou copie para um aplicativo externo.
8. Marque manualmente respostas positivas ou negativas. O programa não lê a caixa de entrada.

Os atalhos de categorias selecionam grupos; você também pode compor qualquer combinação pelas caixas individuais. Loja religiosa, brinquedos e presentes são tipos de estabelecimento, não uma confirmação de interesse na coleção ZIP.

## 5. Conectar o Gmail

A integração está implementada, mas sua conta precisa ser autorizada no seu computador. Sua senha do Gmail não é solicitada pelo programa.

1. Abra o [Google Cloud Console](https://console.cloud.google.com/) e crie ou selecione um projeto.
2. Ative a **Gmail API** nesse projeto.
3. Configure a tela de consentimento no **Google Auth Platform**. Para uso pessoal com aplicativo em teste, adicione seu próprio endereço Gmail como usuário de teste.
4. Crie um **ID de cliente OAuth do tipo Aplicativo para computador / Desktop app**. Baixe o arquivo JSON.
5. Coloque esse JSON em `.private/gmail_client.json` dentro da pasta do projeto. Não envie esse arquivo em conversas nem o publique em repositórios.
6. Inicie o programa e entre pelo endereço **http://127.0.0.1:8000**.
7. Abra **Configurações → Conectar Gmail**, escolha sua conta e autorize o envio.
8. O retorno do Google usa `http://127.0.0.1:8000/gmail/callback/`. Mantenha o programa aberto na porta 8000 durante a autorização.

A permissão solicitada é `gmail.send`. Não há leitura automática de respostas. Tokens ficam em `.private/gmail_token.json`, com acesso local restrito ao usuário do sistema. A autorização pode precisar ser renovada conforme a configuração do aplicativo no Google; reconecte pelo painel quando necessário.

Se o Google retornar `access_denied`, confira o usuário de teste e a tela de consentimento. Se retornar erro de cliente/redirect, confirme que o arquivo foi criado para **Desktop app**, e que o navegador está usando `127.0.0.1:8000`. Não troque para uma configuração de servidor web sem ajustar a integração.

**Envio e confirmação:** clicar uma segunda vez no mesmo formulário não repete o envio. Um timeout pode ocorrer depois de o Gmail aceitar a mensagem; nesse caso, o histórico fica como confirmação pendente. Confira a pasta Enviados antes de abrir outra composição e tentar novamente. Aceito pelo Gmail não significa que o destinatário leu ou que a entrega final foi concluída.

Referências oficiais:

- [OAuth para aplicativos de computador](https://developers.google.com/identity/protocols/oauth2/native-app)
- [Gmail API — início rápido em Python](https://developers.google.com/workspace/gmail/api/quickstart/python)
- [Gmail API — criar e enviar mensagens](https://developers.google.com/workspace/gmail/api/guides/sending)

## 6. Cobertura e limites da busca

A busca ativa usa **Geoapify Places**; a seleção territorial e seus contornos usam **Geoapify Geocoding e Boundaries**. Nenhuma dessas funções depende do Overpass. O mapa de fundo continua usando tiles do OpenStreetMap, um serviço distinto do Overpass.

| Categoria | Busca e classificação |
|---|---|
| Artigos religiosos | Comércio com `shop=religion` ou indícios religiosos no nome/dados |
| Livrarias religiosas | Livrarias com indícios religiosos |
| Lembranças religiosas / santuários | Presentes/lembranças com indícios religiosos |
| Brinquedos e pelúcias | `commercial.toy_and_game` ou `shop=toys` |
| Presentes e lembranças | `commercial.gift_and_souvenir` ou `shop=gift/souvenir` |
| Produtos para bebês | `commercial.baby_goods` ou `shop=baby_goods` |

A Geoapify não oferece uma categoria específica de comércio religioso. Quando selecionada, o programa consulta comércio e filtra os indícios disponíveis, com aviso explícito. Não inclui igrejas sem comércio. A classificação pode ter falsos positivos/negativos e não confirma interesse nos produtos ZIP. Nenhuma religião de pessoas é inferida.

Contatos só aparecem quando disponíveis nos dados retornados, ou adicionados por você. Não há varredura de sites nem enriquecimento automático de e-mails. A seleção de categorias não garante cobertura completa da região.

Itália/Espanha usam províncias; França, departamentos; Portugal, distritos e regiões autônomas. Cidades são municípios/comunas. O código verifica `admin_level` nos limites retornados. Ausências da fonte são informadas; cidades de lojas não são inventadas. Os polígonos são simplificados (aproximadamente 1 km), e o filtro de busca utiliza o identificador da área da Geoapify, não o retângulo visível no mapa.

Passe o mouse sobre o contorno para destacá-lo, clique para selecionar e aproximar. Os campos abaixo fazem a mesma seleção. O botão de voltar sobe um nível. Após escolher a província, deixar município vazio busca em toda a província. O atalho **Usar minha localização e buscar por raio** abre a busca existente, solicita permissão e permite ajustar o ponto e raio antes de buscar lojas.

Limites ficam em cache por 7 dias, buscas administrativas por 1 hora. Navegar entre contornos consome créditos, inclusive por polígono retornado; o cache evita repetir as consultas. Não há consultas ao mover o mouse. A chave fica somente no servidor. Buscas por proximidade não guardam a origem nem a resposta em cache. A Geoapify recebe o ponto escolhido quando você solicita novas lojas; o servidor de tiles recebe os pedidos do fundo do mapa.

Uma busca processa até 5 páginas de 100 estabelecimentos da fonte, com aviso de resultado parcial ao atingir o limite ou o orçamento de tempo. O limite conta os estabelecimentos examinados antes da classificação religiosa, não apenas os exibidos. Para reduzir custo e melhorar cobertura, refine o município ou raio. `GEOAPIFY_MAX_PAGES` no `.env` permite entre 1 e 10 páginas. Um erro da API em qualquer página impede a importação daquela busca; não existe repetição automática paga.

A identidade OSM (`node/123`, `way/123`, etc.) é preservada quando fornecida pela Geoapify, mantendo estados antigos. Quando só existe ID Geoapify, usa-se uma identidade separada; possíveis duplicatas continuam sujeitas à revisão manual.

Referências: [Geoapify Places](https://apidocs.geoapify.com/docs/places/), [Boundaries](https://apidocs.geoapify.com/docs/boundaries/), [Geoapify](https://www.geoapify.com/), [OpenStreetMap / ODbL](https://www.openstreetmap.org/copyright).

## 7. Dados, backup e manutenção

O banco contém lojas, resultados descartados, textos-base e histórico. Os PDFs ficam em `media/`. Para backup completo, preserve o PostgreSQL e `media/`; guarde `.env` e `.private/` separadamente e de forma privada. A exportação Excel contém somente lojas, não é um backup completo do sistema.

Exemplo de backup do banco, com senha solicitada no terminal:

```bash
pg_dump -h 127.0.0.1 -U prospecting -W -Fc prospecting > prospecting-backup.dump
```

Não inclua `.env`, `.private`, banco ou contatos reais em commits. `.gitignore` já cobre os arquivos locais mais comuns. Trocar o PDF padrão não altera o texto nem o nome do anexo registrados nos e-mails antigos; o histórico não guarda uma segunda cópia de cada PDF enviado.

## 8. Testes e código

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python manage.py check
python manage.py makemigrations --check --dry-run
```

Por padrão, os testes usam um banco SQLite temporário, separado da configuração local. Para rodar os testes no PostgreSQL, defina `DATABASE_URL` no ambiente para um banco de teste; o usuário deve ter permissão de criar o banco temporário usado pelo Django. O workflow `.github/workflows/tests.yml` está preparado com PostgreSQL 16.

Veja `VALIDACAO.md` para o que foi efetivamente executado e os limites desta entrega.

| Arquivo / pasta | Responsabilidade |
|---|---|
| `crm/models.py` | Lojas, resultados de busca, modelos, configuração e histórico |
| `crm/services/geoapify.py` | Consulta Geoapify, limites geográficos e importação de candidatos |
| `static/area-map.js` | Seleção territorial sincronizada entre mapa e campos |
| `crm/services/osm.py` | Código legado e utilitários de compatibilidade; fora da busca ativa |
| `crm/services/duplicates.py` | Comparação de possíveis duplicatas |
| `crm/services/review.py` | Aprovação transacional, preservando a unicidade |
| `crm/services/messaging.py` | Renderização dos textos-base e interface para futuro provedor de IA |
| `crm/services/gmail.py` | Autorização de envio, MIME, anexo e prevenção de repetição |
| `crm/views.py` | Fluxos do painel e exportação |
| `templates/`, `static/` | Painel escuro; sem dependência de fontes ou scripts de terceiros |
| `tests/` | Testes de regras, fluxos, exportação e envio simulado |

Para adicionar IA depois, implemente um provedor com `generate(store, template, config)` retornando `subject` e `body`, e altere `MESSAGE_PROVIDER` nas configurações. A revisão, o envio e a cópia continuam separados do gerador. Nenhuma chave de IA é necessária nesta versão; um provedor de IA real ainda não foi implementado.
