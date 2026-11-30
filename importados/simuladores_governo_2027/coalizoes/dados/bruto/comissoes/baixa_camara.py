import json, urllib.request, time, sys
B = "https://dadosabertos.camara.leg.br/api/v2"
def get(u):
    for t in range(4):
        try:
            r = urllib.request.Request(u, headers={"Accept": "application/json"})
            return json.load(urllib.request.urlopen(r, timeout=40))
        except Exception as e:
            time.sleep(2 + 2 * t); err = e
    raise err
def todos(u):
    out = []
    while u:
        j = get(u); out += j["dados"]; u = next((l["href"] for l in j.get("links", []) if l["rel"] == "next"), None)
    return out
orgs = todos(B + "/orgaos?codTipoOrgao=2&itens=100&ordem=ASC&ordenarPor=sigla")
json.dump(orgs, open("cam_orgaos.json", "w"), ensure_ascii=False)
print(len(orgs), [o["sigla"] for o in orgs])
res = {}
for o in orgs:
    try:
        res[o["sigla"]] = todos(B + f"/orgaos/{o['id']}/membros?dataInicio=2023-02-01&dataFim=2026-11-19&itens=100")
    except Exception as e:
        print("falha", o["sigla"], e); res[o["sigla"]] = None
    time.sleep(0.2)
json.dump(res, open("cam_membros_2023_2026.json", "w"), ensure_ascii=False)
print({k: (len(v) if v is not None else None) for k, v in res.items()})
