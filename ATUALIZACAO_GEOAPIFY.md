# Atualização: Geoapify e seleção pelo mapa

Esta atualização substitui a busca Overpass pela Geoapify. Preserva o tema escuro, filtros, lojas, descartados, textos-base, Gmail e histórico. Acrescenta contornos clicáveis acima dos filtros, zoom na seleção e sincronização com os campos. Os níveis continuam país → província/distrito/departamento → município.

## Atualizar a instalação existente

1. Pare o programa com **Ctrl+C** no terminal onde está rodando.
2. Faça backup do banco PostgreSQL e de `media/`. Preserve também `.env`, `.private/` e `.venv/`.
3. Extraia o ZIP novo em outra pasta. Copie o conteúdo da pasta `european-retail-prospecting` extraída **para dentro da sua pasta instalada**, substituindo os arquivos de código. O ZIP não contém seu `.env`, tokens, banco nem uploads. Não apague a pasta instalada nem os arquivos privados. Quem fez mudanças próprias no código deve guardar uma cópia antes de substituir.
4. Abra o terminal na pasta instalada (a que contém `manage.py`, `.env` e `.venv`). Execute:

```bash
.venv/bin/python configurar_geoapify.py
bash atualizar.sh
bash iniciar.sh
```

O primeiro comando pede a chave com entrada oculta. Cole a mesma chave que funcionou no teste e pressione Enter. Ele atualiza somente `GEOAPIFY_API_KEY` no `.env`; não altera sua senha PostgreSQL nem a chave do Django. Não precisa remover `OVERPASS_URL`: ela não é usada pela busca nova.

5. Abra `http://127.0.0.1:8000` e pressione **Ctrl+Shift+R** para renovar os arquivos JavaScript/CSS.

A migração acrescenta metadados às buscas antigas com valores padrão. Não recria tabelas de lojas nem apaga dados. Não precisa instalar dependências novas.

## Usar o mapa

- Em **Buscar lojas**, passe o mouse sobre um país para destacá-lo; clique para selecionar.
- Clique numa província/distrito/departamento e, opcionalmente, num município. O mapa aproxima a área e atualiza os campos abaixo.
- Os campos abaixo continuam disponíveis, inclusive quando o mapa não carrega.
- **Ver províncias / distritos** e **Ver países** permitem voltar. Município vazio significa toda a área selecionada.
- **Usar minha localização e buscar por raio** abre a tela de proximidade e solicita a permissão do navegador. Confira país, ponto, raio e categorias antes de clicar em buscar.
- Carregar contornos não pesquisa lojas. A busca de lojas só começa com seu comando.

## Limites que aparecem no painel

- **Chave ausente/inválida:** configure a chave e reinicie o servidor.
- **Acesso negado:** confira restrições da chave (a chamada sai do servidor Python, não do navegador).
- **Cota atingida:** aguarde a renovação da cota no provedor.
- **Busca parcial:** reduza o raio ou selecione município. O padrão examina até 500 estabelecimentos por busca, antes da classificação local, para limitar o consumo de créditos. Pode ajustar `GEOAPIFY_MAX_PAGES=5` entre 1 e 10 páginas de 100 no `.env` e reiniciar.
- **Categorias religiosas:** são identificadas por indícios no nome/dados; não representam cobertura completa nem confirmação do catálogo vendido. Igrejas não entram como lojas sem indício de comércio.
- **Sem e-mail:** a API não garante contatos; o aviso de dado ausente permanece.

Geoapify cobra créditos pelas consultas e pelos contornos retornados. Os contornos ficam em cache por 7 dias. O fundo visual continua OpenStreetMap; indisponibilidade dos tiles não significa falha da API de busca.

## Conferência após atualizar

1. Verifique se lojas, textos-base e histórico continuam aparecendo.
2. Escolha Itália e uma província no mapa; confirme que o campo acompanha a escolha.
3. Escolha um município no campo e confira o zoom/contorno.
4. Faça uma busca pequena de brinquedos, revise um resultado e confira endereço/contatos.
5. Teste localização: negar permissão deve permitir escolher o ponto manualmente.

A consulta autenticada de brinquedos funcionou no seu computador. Esta entrega é validada com testes automatizados e respostas simuladas; os limites administrativos reais e a qualidade dos contatos precisam ser conferidos com sua chave após instalar. A chave não foi compartilhada com o assistente.
