# Validação atual — 12/11/2026

- **71 testes Python passaram** com Django 5.2.19, Python 3.12 e SQLite temporário.
- Teste de interação JavaScript sem dependências passou: clique em polígonos, hover sem requisição, seleção pelos campos, zoom, retorno de nível e descarte de respostas atrasadas.
- `manage.py check`, `makemigrations --check --dry-run`, Ruff e `node --check` passaram.
- APIs reais de busca e contornos não foram chamadas com a chave do usuário neste ambiente. O usuário confirmou sucesso de uma consulta autenticada de brinquedos no computador dele. A integração foi verificada com respostas simuladas baseadas nos contratos oficiais Geoapify.
- Cobertura nova: chave ausente, 401/403/429, timeout, resposta inválida, cache, paginação, aviso de busca parcial, falha sem importação parcial, classificação religiosa sem importar igrejas, país e raio, contatos, identidade OSM preservada, IDs Geoapify longos, seleção de limites por nível administrativo e IDs de áreas validados no servidor.
- Os testes anteriores de revisão, Gmail simulado, duplicatas, exportação e preservação de dados continuam passando.
- **Inspeção visual em navegador não concluída:** o Chromium instalado não iniciou neste ambiente. O teste JavaScript usa DOM/Leaflet simulados; não substitui a conferência visual do mapa real, dos tiles e da permissão de localização no computador do usuário.
- PostgreSQL real e Gmail real permanecem sem teste neste ambiente; nenhum e-mail foi enviado. Instalação e migração devem ser executadas na pasta existente conforme `ATUALIZACAO_GEOAPIFY.md`, preservando o banco e arquivos privados.
- Um aviso de depreciação do Django sobre `FORMS_URLFIELD_ASSUME_HTTPS` permanece; não é falha dos testes.

## Verificação local após atualização

1. Conferir lojas, descartados, textos-base e histórico existentes.
2. Selecionar país e província pelo mapa; conferir campos e zoom.
3. Selecionar município pelo campo; conferir contorno e voltar um nível.
4. Buscar brinquedos numa área pequena; revisar endereço e contatos.
5. Buscar por localização, testar permissão negada e ajuste manual do ponto.
6. Confirmar se a cobertura de lojas religiosas e dos limites administrativos atende à sua região.
