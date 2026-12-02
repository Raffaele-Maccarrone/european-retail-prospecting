/* Administrative selection only. Hover never makes a network request. */
document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('discovery-form');
    if (!form) return;
    const country = document.getElementById('country');
    const region = document.getElementById('region');
    const city = document.getElementById('city');
    const status = document.getElementById('area-status');
    const selection = document.getElementById('area-selection');
    const submit = document.getElementById('search-button');
    const back = document.getElementById('area-back');
    const notice = document.querySelector('#area-map + .map-notice');
    let map = null, layer = null, outline = null;
    let countryItems = [], regionItems = [], cityItems = [], revision = 0;
    if (typeof L !== 'undefined') {
        const config = JSON.parse(document.getElementById('map-config').textContent);
        map = L.map('area-map', {scrollWheelZoom: false}).setView([44, 5], 4);
        L.tileLayer(config.tile_url, {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors · <a href="https://www.geoapify.com/">Geoapify</a>',
            referrerPolicy: 'strict-origin-when-cross-origin'
        }).addTo(map).on('tileerror', () => {notice.textContent = 'Fundo do mapa indisponível. Você pode usar os contornos e os campos abaixo.';});
        layer = L.featureGroup().addTo(map);
        outline = L.featureGroup().addTo(map);
        L.control.scale({imperial: false}).addTo(map);
    } else notice.textContent = 'Mapa indisponível. Use os campos abaixo.';
    const find = (items, value) => items.find(x => x.id === value);
    function fill(select, items, placeholder) {
        select.replaceChildren(new Option(placeholder, ''));
        items.forEach(item => select.add(new Option(item.name, item.id)));
        select.disabled = !items.length;
    }
    function labels() {
        const parts = [country.selectedOptions[0]?.text, find(regionItems, region.value)?.name, find(cityItems, city.value)?.name].filter(Boolean);
        selection.textContent = country.value ? 'Área selecionada: ' + parts.join(' → ') : 'Selecione um país no mapa ou nos campos abaixo.';
        back.textContent = region.value ? '← Ver províncias / distritos' : '← Ver países';
        back.disabled = !country.value;
        submit.disabled = !region.value;
    }
    function draw(items, chosen, onChoose, parent, zoom = true) {
        if (!map) return;
        layer.clearLayers(); outline.clearLayers();
        if (parent?.geometry) L.geoJSON({type: 'Feature', properties: {}, geometry: parent.geometry}, {
            style: {color: '#7de1bd', weight: 3, fillOpacity: 0.02}, interactive: false
        }).addTo(outline);
        items.forEach(item => {
            if (!item.geometry) return;
            const selected = item.id === chosen;
            const style = {color: selected ? '#7de1bd' : '#9dc7ff', weight: selected ? 3 : 1.5, fillOpacity: selected ? 0.25 : 0.07};
            const feature = L.geoJSON({type: 'Feature', geometry: item.geometry, properties: {}}, {
                style,
                pointToLayer: (_, latlng) => L.circleMarker(latlng, {radius: 7, ...style})
            }).addTo(layer);
            const label = document.createElement('span'); label.textContent = item.name;
            feature.bindTooltip(label, {sticky: true});
            feature.on('mouseover', () => feature.setStyle({weight: 3, fillOpacity: 0.3}));
            feature.on('mouseout', () => feature.setStyle(style));
            feature.on('click', () => onChoose(item.id));
        });
        if (zoom) {
            const target = parent?.geometry ? outline : layer;
            if (target.getBounds().isValid()) map.fitBounds(target.getBounds(), {padding: [20, 20], maxZoom: 12});
        }
    }
    async function get(url) {
        const response = await fetch(url, {headers: {'Accept': 'application/json'}});
        if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('Sessão expirada. Entre novamente no painel.');
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Falha ao carregar áreas.');
        return data.items;
    }
    async function loadCountries() {
        const expected = revision;
        status.textContent = 'Carregando os contornos dos países…';
        try {
            countryItems = await get('/areas/countries/');
            if (revision !== expected || country.value) return;
            draw(countryItems, '', chooseCountry, null);
            status.textContent = 'Clique em Portugal, Espanha, Itália ou França.';
        } catch (error) {if (revision === expected) status.textContent = error.message;}
        labels();
    }
    async function chooseCountry(value) {
        country.value = value;
        const current = ++revision;
        regionItems = []; cityItems = [];
        fill(region, [], 'Selecione a área'); fill(city, [], 'Toda a área selecionada');
        labels();
        if (!value) {draw(countryItems, '', chooseCountry, null); status.textContent = ''; return;}
        const parent = find(countryItems, value);
        draw(parent ? [parent] : [], value, () => {}, parent);
        status.textContent = 'Carregando províncias / distritos / departamentos…';
        try {
            const items = await get('/areas/?' + new URLSearchParams({country: value}));
            if (revision !== current) return;
            regionItems = items;
            fill(region, items, 'Selecione a área');
            draw(items, '', chooseRegion, parent);
            status.textContent = items.length ? 'Selecione uma área no mapa ou no campo abaixo.' : 'Nenhuma área disponível na fonte para este país.';
        } catch (error) {if (revision === current) status.textContent = error.message;}
        if (revision === current) labels();
    }
    async function chooseRegion(value) {
        region.value = value;
        const current = ++revision;
        cityItems = []; fill(city, [], 'Toda a área selecionada'); labels();
        if (!value) {draw(regionItems, '', chooseRegion, find(countryItems, country.value));status.textContent = '';return;}
        const parent = find(regionItems, value);
        draw(parent ? [parent] : [], value, () => {}, parent);
        status.textContent = 'Carregando municípios… Você já pode buscar em toda a área selecionada.';
        try {
            const items = await get('/areas/?' + new URLSearchParams({country: country.value, region: value}));
            if (revision !== current) return;
            cityItems = items; fill(city, items, 'Toda a área selecionada');
            draw(items, '', chooseCity, parent);
            status.textContent = items.length ? 'Busque em toda a área ou escolha um município.' : 'Municípios indisponíveis na fonte. Você pode buscar em toda a área.';
        } catch (error) {if (revision === current) status.textContent = error.message + ' Você pode buscar em toda a área selecionada.';}
        if (revision === current) labels();
    }
    function chooseCity(value) {
        city.value = value; revision++; labels();
        const parent = find(cityItems, value) || find(regionItems, region.value);
        draw(cityItems, value, chooseCity, parent);
        status.textContent = value ? 'Município selecionado. Defina as categorias e clique em Buscar lojas.' : 'Busca em toda a área selecionada.';
    }
    country.addEventListener('change', () => chooseCountry(country.value));
    region.addEventListener('change', () => chooseRegion(region.value));
    city.addEventListener('change', () => chooseCity(city.value));
    back.addEventListener('click', () => region.value ? chooseRegion('') : chooseCountry(''));
    document.getElementById('area-retry').addEventListener('click', () => region.value ? chooseRegion(region.value) : country.value ? chooseCountry(country.value) : loadCountries());
    form.addEventListener('submit', event => {
        if (!region.value || !form.querySelector('[name=categories]:checked')) {
            event.preventDefault(); status.textContent = 'Selecione uma área e ao menos uma categoria.'; return;
        }
        submit.disabled = true; submit.textContent = 'Buscando…';
        document.getElementById('search-status').textContent = 'Buscando na Geoapify. Aguarde sem reenviar.';
    });
    loadCountries();
});
