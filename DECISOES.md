# Decisões aprovadas

- Todo o catálogo, com foco na coleção religiosa de bonecos/pelúcias.
- Portugal, Espanha, Itália e França; área administrativa intermediária e cidade opcional.
- Atualização de 12/11/2026: Geoapify substitui Overpass na busca ativa e nos limites administrativos. OSM continua como fonte subjacente e fundo cartográfico.
- Mapa acima dos filtros: hover destaca, clique seleciona; zoom e campos sincronizados.
- Usuário confirmou manter país → província/distrito/departamento → município, sem novo nível de estado/região.
- Busca por localização permanece acessível por botão, com permissão e escolha de raio.
- Atalho Religiosos inclui artigos religiosos, livrarias religiosas, lembranças religiosas, brinquedos/pelúcias e presentes; bebês opcionais.
- Modelagem original Store preservada com unicidade condicional de origem e identificador externo; nome e cidade não são únicos.
- Endereço, código postal e telefone opcionais.
- Possíveis duplicatas sinalizadas; sem mescla automática. Nome comparado sem diferença de caixa e espaços extras. Nome, site ou e-mail iguais sinalizam apenas na mesma cidade e país.
- Resultados revisados antes do cadastro; descartados guardados e recuperáveis.
- Dados ausentes indicados sem bloquear aprovação.
- Filtro Somente com e-mail desligado por padrão e fácil de alternar.
- Painel próprio, exclusivamente escuro, menu lateral e tabelas.
- Situações: Não contatada (padrão), Contatada, Resposta positiva, Resposta negativa.
- Sem anotações e sem data de próximo contato.
- Exportação Excel respeitando filtros.
- Gmail com revisão e ação de envio explícita; mensagens para outros canais somente copiadas.
- Idioma inicial pelo país, alterável por mensagem.
- Textos-base editáveis globalmente no painel; arquitetura permite adicionar IA depois.
- Histórico por loja. Envio confirmado altera Não contatada para Contatada.
- PDF padrão substituível, anexo opcional desmarcado inicialmente.
- Execução local no computador, via navegador, usando Ubuntu/WSL2.

Detalhes técnicos usados para implementar essas escolhas: Django 5.2, PostgreSQL, API de leitura DRF, OAuth do Gmail, cache local das consultas, formulários com CSRF e usuário administrador local. Não há credenciais, contatos reais ou envios feitos no pacote.

## Atualização aprovada: mapas

- Mapa das lojas com acesso à ficha/revisão pelos marcadores.
- Localização somente por botão e com autorização do navegador; ponto ajustável manualmente.
- Distância em linha reta e ordenação por proximidade.
- Dois modos: contatos já salvos próximos e descoberta de novas lojas próximas.
- Categorias mantidas; busca por raio ou uso da busca administrativa existente.
