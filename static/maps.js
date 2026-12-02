/* No background geolocation, storage of user positions, or automatic discovery. */
document.addEventListener('DOMContentLoaded', () => {
    const configElement = document.getElementById('map-config');
    if (!configElement) return;
    const config = JSON.parse(configElement.textContent);
    const listElement = document.getElementById('list-map');
    const nearbyElement = document.getElementById('nearby-map');
    if (!listElement && !nearbyElement) return;
    if (typeof L === 'undefined') {
        document.querySelectorAll('.map-notice').forEach(el => el.textContent = 'O mapa não pôde ser carregado. As listas continuam disponíveis.');
        return;
    }
    function makeMap(element) {
        const map = L.map(element, {scrollWheelZoom:false}).setView([43, 5], 5);
        const tiles = L.tileLayer(config.tile_url, {
            maxZoom:19,
            attribution:'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
            referrerPolicy:'strict-origin-when-cross-origin'
        }).addTo(map);
        tiles.on('tileerror', () => {
            element.parentElement.querySelector('.map-notice').textContent = 'O fundo do mapa está indisponível. Verifique a conexão; os marcadores e a lista continuam disponíveis.';
        });
        L.control.scale({imperial:false}).addTo(map);
        return map;
    }
    function addPoint(group, item) {
        const box = document.createElement('div');
        const title = document.createElement('strong'); title.textContent = item.name; box.append(title);
        const address = document.createElement('p'); address.textContent = [item.address,item.city,item.country].filter(Boolean).join(' · '); box.append(address);
        if (item.distance_km !== undefined) {
            const distance = document.createElement('p');distance.textContent = item.distance_km.toLocaleString('pt-BR',{maximumFractionDigits:2})+' km em linha reta';box.append(distance);
        }
        if (item.url) {const link = document.createElement('a');link.href = item.url;link.textContent = item.kind === 'candidate' ? 'Revisar loja →' : 'Abrir loja →';box.append(link);}
        return L.circleMarker([item.lat,item.lon],{radius:8,color:item.kind==='candidate'?'#ffc979':'#7de1bd',fillOpacity:0.85,weight:2,bubblingMouseEvents:false}).addTo(group).bindPopup(box);
    }
    if (listElement) {
        const map = makeMap(listElement);
        const data = JSON.parse(document.getElementById('list-map-points').textContent);
        const markers = L.featureGroup().addTo(map);
        data.forEach(item => addPoint(markers,item));
        if (data.length) map.fitBounds(markers.getBounds(),{padding:[30,30],maxZoom:15});
        else listElement.parentElement.querySelector('.map-notice').textContent = 'Nenhuma coordenada disponível para os registros desta página.';
    }
    if (!nearbyElement) return;
    const map = makeMap(nearbyElement);
    const results = L.featureGroup().addTo(map);
    const form = document.getElementById('nearby-form');
    const latInput = document.getElementById('origin-lat');
    const lonInput = document.getElementById('origin-lon');
    const locStatus = document.getElementById('location-status');
    const resultStatus = document.getElementById('nearby-status');
    const rows = document.getElementById('nearby-rows');
    const reviewLink = document.getElementById('nearby-review-link');
    const submit = document.getElementById('nearby-submit');
    let origin = null, circle = null, revision = 0, locating = false, busy = false;
    function clearResults() {
        revision++; results.clearLayers(); rows.replaceChildren(); reviewLink.hidden=true;
        resultStatus.textContent='Filtros ou origem alterados. Clique em Buscar neste raio para atualizar os resultados.';
    }
    function validOrigin() {
        if (!latInput.value || !lonInput.value) return false;
        const lat=Number(latInput.value), lon=Number(lonInput.value);
        return Number.isFinite(lat)&&Number.isFinite(lon)&&lat>=-90&&lat<=90&&lon>=-180&&lon<=180;
    }
    function setOrigin(lat,lon,description,pan=true) {
        latInput.value=lat.toFixed(7);lonInput.value=lon.toFixed(7);
        if (origin) map.removeLayer(origin);
        if (circle) map.removeLayer(circle);
        origin=L.circleMarker([lat,lon],{radius:9,color:'#9dc7ff',fillColor:'#357cdd',fillOpacity:1,bubblingMouseEvents:false}).addTo(map).bindPopup('Ponto de partida selecionado');
        const radius=Number(form.elements.radius.value);
        if (Number.isFinite(radius)&&radius>=1&&radius<=100) circle=L.circle([lat,lon],{radius:radius*1000,color:'#739bd5',weight:1,fillOpacity:0.04,interactive:false}).addTo(map);
        if(pan)map.setView([lat,lon],12);
        locStatus.textContent=description;
        clearResults();
    }
    map.on('click', event => setOrigin(event.latlng.lat,event.latlng.lng,'Ponto ajustado manualmente. Clique em Buscar neste raio.',false));
    [latInput,lonInput].forEach(input=>input.addEventListener('change',()=>{if(validOrigin())setOrigin(Number(latInput.value),Number(lonInput.value),'Coordenadas ajustadas manualmente.');else clearResults();}));
    form.addEventListener('change',event=>{
        if(event.target===latInput||event.target===lonInput)return;
        if(event.target.name==='radius'&&validOrigin())setOrigin(Number(latInput.value),Number(lonInput.value),'Raio alterado. Clique em Buscar neste raio.',false);
        else clearResults();
    });
    document.querySelectorAll('[data-preset]').forEach(b=>b.addEventListener('click',clearResults));
    const locateButton = document.getElementById('use-location');
    locateButton.addEventListener('click',()=>{
        if(locating)return;
        if(!navigator.geolocation){locStatus.textContent='Localização não disponível. Clique no mapa ou preencha as coordenadas.';return;}
        locating=true; const expected=revision; locStatus.textContent='Aguardando autorização e localização do navegador…';
        navigator.geolocation.getCurrentPosition(position=>{
            locating=false;
            if(revision!==expected){locStatus.textContent='O ponto foi alterado enquanto a localização era obtida. Mantido o ponto escolhido.';return;}
            const c=position.coords;
            setOrigin(c.latitude,c.longitude,'Localização obtida. Margem de precisão informada: '+Math.round(c.accuracy)+' m. Confira e ajuste o ponto se necessário.');
        },error=>{
            locating=false;
            const descriptions={1:'Permissão de localização negada.',2:'O navegador não conseguiu determinar sua localização.',3:'A localização demorou além do limite.'};
            locStatus.textContent=(descriptions[error.code]||'Não foi possível obter sua localização.')+' Clique no mapa ou preencha as coordenadas.';
        },{enableHighAccuracy:true,timeout:15000,maximumAge:60000});
    });
    if (new URLSearchParams(location.search).get('locate') === '1') locateButton.click();
    form.addEventListener('submit',async event=>{
        event.preventDefault(); if(busy)return;
        if(!validOrigin()){locStatus.textContent='Selecione um ponto válido no mapa.';return;}
        if(!form.querySelector('[name=categories]:checked')){resultStatus.textContent='Selecione ao menos uma categoria.';return;}
        const current=revision; const payload=new FormData(form);
        busy=true;submit.disabled=true;resultStatus.textContent='Buscando na Geoapify… Aguarde sem reenviar.';
        try {
            const response=await fetch(form.action,{method:'POST',body:payload,headers:{'X-CSRFToken':payload.get('csrfmiddlewaretoken')}});
            const data=await response.json();
            if(current!==revision)return;
            if(!response.ok)throw new Error(data.error||'Não foi possível concluir a busca.');
            results.clearLayers();rows.replaceChildren();
            data.items.forEach(item=>{
                const marker=addPoint(results,item); const tr=document.createElement('tr');
                [item.name,[item.address,item.city].filter(Boolean).join(' · ')||'Endereço ausente',item.distance_km.toLocaleString('pt-BR',{maximumFractionDigits:2})+' km',item.email||'E-mail ausente'].forEach(value=>{const td=document.createElement('td');td.textContent=value;tr.append(td);});
                const actions=document.createElement('td');const focus=document.createElement('button');focus.type='button';focus.className='small';focus.textContent='No mapa';focus.addEventListener('click',()=>{map.setView(marker.getLatLng(),16);marker.openPopup();});actions.append(focus);
                const link=document.createElement('a');link.href=item.url;link.textContent=item.kind==='candidate'?' Revisar →':' Abrir →';actions.append(link);tr.append(actions);rows.append(tr);
            });
            resultStatus.textContent=data.items.length+' loja(s), da mais próxima à mais distante.'+(data.missing_coordinates?' '+data.missing_coordinates+' loja(s) dos filtros estão sem coordenadas e não puderam ser comparadas.':'')+(payload.get('mode')==='new'?' Aprovados e descartados não reaparecem nesta fila.':'')+(data.warning?' '+data.warning:'');
            if(data.run_url){reviewLink.href=data.run_url;reviewLink.hidden=false;}else reviewLink.hidden=true;
        }catch(error){if(current===revision)resultStatus.textContent=error.message==='Unexpected token'?'Sessão expirada. Entre novamente no painel.':error.message;}
        finally{busy=false;submit.disabled=false;}
    });
});
