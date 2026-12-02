> Para a versão atual, siga primeiro **ATUALIZACAO_GEOAPIFY.md**. O preenchimento de coordenadas agora requer chave Geoapify e faz até 100 consultas individuais por execução.

# Atualização: mapa e proximidade

## Para quem já instalou a primeira versão

1. Pare o servidor no terminal com **Ctrl+C**.
2. Faça um backup do banco e da pasta do projeto. Não apague o projeto instalado.
3. Extraia este novo ZIP em **outra pasta** e copie o conteúdo de `european-retail-prospecting` sobre a pasta instalada, substituindo os arquivos de código. O pacote não contém `.env`, `.private`, `.venv`, `media/` nem banco: **mantenha essas pastas/arquivos atuais**. Assim sua senha, conexão Gmail e catálogo continuam disponíveis.
4. No terminal, dentro da pasta instalada (a que contém seu `.env` e `.venv`), execute:

```bash
bash atualizar.sh
```

5. Se já tinha lojas na primeira versão, obtenha as coordenadas cadastradas no OpenStreetMap:

```bash
.venv/bin/python manage.py refresh_coordinates
```

Esse comando consulta no máximo 100 objetos por execução, usando apenas seus identificadores exatos no OSM. Ele preenche posições ausentes, sem alterar nome, e-mail, telefone, aprovação ou situação comercial. Pode ser executado novamente se houver mais registros. Depende da disponibilidade da fonte; objetos removidos ou sem coordenadas podem continuar sem posição. Lojas manuais sem ID OSM não são geocodificadas por nome/endereço.

6. Inicie novamente:

```bash
bash iniciar.sh
```

7. No navegador, use **Ctrl+Shift+R** para carregar os arquivos JavaScript e CSS atualizados.

Não é necessário recriar o usuário nem reinstalar o banco. A migração `0002` apenas acrescenta latitude e longitude opcionais às lojas.

## Usar o mapa

- **Lojas salvas, Revisar resultados e ficha da loja:** um mapa mostra os registros com coordenadas da página atual. Clique no marcador para abrir/revisar a loja. Resultados sem posição continuam na tabela e são contabilizados em um aviso.
- **Mapa e proximidade:** escolha entre **Lojas salvas próximas** e **Encontrar novas lojas próximas**.
- Clique em **Usar minha localização**, autorize no navegador e confira a margem de precisão. Não há solicitação automática nem rastreamento contínuo.
- Se o computador localizar incorretamente, clique no mapa para mudar o ponto. Também pode preencher latitude/longitude manualmente.
- Escolha o país, o raio (1 a 100 km) e as categorias. O país selecionado limita a busca — perto de uma fronteira, selecione o outro país para pesquisar nele.
- Clique em **Buscar neste raio**. Resultados aparecem ordenados da menor para a maior distância.
- Distância é em **linha reta**, não distância de carro, caminhada ou tempo de viagem. Edificações/relações do OSM usam seu ponto central aproximado.
- Novas lojas vão para revisão. Aprovados e descartados não reaparecem como novos. Os mesmos critérios de duplicatas continuam válidos.
- Para buscar a **província/distrito/departamento inteiro**, use o atalho para a tela Buscar lojas por área. A localização não escolhe automaticamente a divisão administrativa.

## Localização e conexão

O ponto de origem permanece apenas na página e nas requisições necessárias à busca; não é salvo no perfil ou no histórico de buscas. Alterar ponto/filtros limpa os resultados exibidos para evitar mostrar distâncias calculadas de outro lugar. Recarregar a página limpa a origem.

Consultar lojas já salvas calcula distâncias no seu aplicativo local. Buscar novas lojas transmite as coordenadas escolhidas à Geoapify. O fundo do mapa consulta imagens dos servidores OpenStreetMap conforme a área visível. Há crédito visível no mapa; não há download em massa nem modo offline. Leaflet 1.9.4 está incluído localmente com a licença.

O mapa precisa de internet para carregar o fundo. Se ele falhar, a lista continua utilizável. A geolocalização depende do navegador/Windows e pode ser imprecisa, especialmente em computadores sem GPS. Use `http://127.0.0.1:8000` e confira as permissões do navegador se houver bloqueio.

Fontes técnicas:

- https://leafletjs.com/reference-1.9.4.html
- https://operations.osmfoundation.org/policies/tiles/
- https://apidocs.geoapify.com/docs/places/

## Arquivos principais desta atualização

- `crm/services/geo.py`: coordenadas e distâncias.
- `crm/services/osm.py`: coordenadas na importação e consultas por raio.
- `crm/management/commands/refresh_coordinates.py`: posições de registros antigos.
- `crm/migrations/0002_store_latitude_store_longitude.py`: atualização do banco.
- `static/maps.js`, `templates/crm/nearby.html`, `templates/crm/list_map.html`: mapa e controles.
- `tests/test_maps.py`: proximidade, coordenadas, preservação de dados e migração.
