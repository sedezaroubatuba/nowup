"""Photographic catalog enrichment for the isolated NowUp demonstration only."""
from copy import deepcopy
from pathlib import Path
import json, re, unicodedata

ROOT = Path(__file__).resolve().parent
MAP = json.loads((ROOT / "demo-real" / "visual-map.json").read_text())
PHOTOS = MAP["products"]
PROFILES = MAP["profiles"]
COVERS = MAP.get("covers",{})

def norm(value):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(value).lower()).encode("ascii", "ignore").decode()).strip()

P = {norm(k): v for k, v in PHOTOS.items()}
A = {norm(k): v for k, v in PROFILES.items()}
PROFILES_BY_SEG = {
    "restaurante":"restaurante brasileiro","comida-brasileira":"restaurante brasileiro","marmitaria":"marmitaria caseira",
    "comida-japonesa":"restaurante japonês sushi","comida-arabe":"restaurante árabe","comida-chinesa":"restaurante chinês",
    "comida-coreana":"restaurante coreano","comida-tailandesa":"restaurante tailandês","comida-italiana":"cantina italiana",
    "comida-mexicana":"taqueria mexicana","comida-indiana":"restaurante indiano","comida-portuguesa":"restaurante português",
    "comida-regional":"restaurante caiçara de frutos do mar","churrascaria":"churrascaria","peixes-e-frutos-do-mar":"restaurante caiçara de frutos do mar",
    "comida-saudavel":"restaurante saudável","vegetariana-e-vegana":"restaurante vegano","congelados":"loja de refeições congeladas",
    "sopas-e-caldos":"sopas e caldos","lanchonete":"lanchonete brasileira","hamburgueria":"hamburgueria artesanal",
    "pizzaria":"pizzaria italiana","pastelaria":"pastelaria","salgados":"loja de salgados","crepes-e-tapiocas":"creperia",
    "acai":"loja de açaí","sorveteria":"sorveteria","confeitaria":"confeitaria","chocolateria":"chocolateria",
    "padaria":"padaria","cafeteria":"cafeteria","sucos-e-vitaminas":"casa de sucos","bebidas-e-distribuidoras":"adega distribuidora de bebidas",
    "supermercado":"supermercado","mercearia":"mercearia","acougue":"açougue","hortifruti":"hortifruti","conveniencia":"conveniência",
    "pet-shop":"pet shop","veterinaria":"clínica veterinária","drogaria":"drogaria","higiene-e-limpeza":"loja de limpeza",
    "perfumaria":"perfumaria","eletronicos":"loja de eletrônicos","papelaria":"papelaria","presentes-e-flores":"floricultura e presentes",
    "brinquedos":"loja de brinquedos","roupas-e-calcados":"loja de roupas e calçados","utilidades-domesticas":"loja de utilidades domésticas",
    "esportes-e-lazer":"loja de esportes","artesanato":"loja de artesanato","ferragens-e-construcao":"loja de ferragens",
    "autopecas":"loja de autopeças",
}
COLA="Coca-Cola lata 350 ml"; COLA2="Coca-Cola garrafa 2 L"
SKOL="Skol lata 350 ml"; BRAHMA="Brahma lata 350 ml"; HEINEKEN="Heineken long neck 330 ml"; HEIN_CAN="Heineken lata 350 ml"
GUARANA="Guaraná Antarctica lata 350 ml"; PEPSI="Pepsi lata 350 ml"; REDBULL="Red Bull lata 250 ml"
WATER="Água mineral 500 ml"; JUICE="Suco natural de laranja 300 ml"
BRANDS=[(COLA,650,549),(COLA2,1390,1190),(GUARANA,590,499),(PEPSI,590,499),(SKOL,449,379),(BRAHMA,479,399),(HEINEKEN,749,649),(HEIN_CAN,699,599),(REDBULL,1190,999),(WATER,350,299)]
BRAND_KEYS={norm(x[0]):x[0] for x in BRANDS}
RENAME={
    "refrigerante cola 350 ml":COLA,"refrigerante cola 2 l":COLA2,
    "cerveja pilsen 350 ml":SKOL,"cerveja puro malte":HEIN_CAN,
    "cerveja long neck":HEINEKEN,"energetico 250 ml":REDBULL,
    "refrigerante cola":COLA, "agua mineral":WATER,
}
# Product labels and descriptions are illustrative; all prices are explicitly fictional.
COMBOS={
    "pizzaria":[("Combo Pizza calabresa + Coca-Cola 2 L","Combo pizza calabresa + Coca-Cola 2 L",6990,5990),
              ("Combo 2 pizzas família + refrigerante","Combo duas pizzas família margherita e calabresa + refrigerante",11990,9990)],
    "hamburgueria":[("Combo 2 hambúrgueres + fritas + Coca-Cola","Combo dois hambúrgueres artesanais + fritas + Coca-Cola",7490,6390),
                   ("Combo X-salada + fritas + Coca-Cola","Combo X-salada + batata frita + Coca-Cola",3990,3290)],
    "lanchonete":[("Combo X-salada + fritas + Coca-Cola","Combo X-salada + batata frita + Coca-Cola",3990,3290),
                 ("Combo casal: 2 hambúrgueres + fritas + Coca-Cola","Combo dois hambúrgueres artesanais + fritas + Coca-Cola",7490,6390)],
    "comida-japonesa":[("Combo sushi 30 peças","Combo sushi 30 peças de salmão e hot roll com molho",8990,7490),
                      ("Combo sushi família 50 peças","Combo sushi 50 peças, nigiri e sashimi, para duas pessoas",14990,12990)],
    "pastelaria":[("Combo pastel + caldo de cana","Combo pastel com caldo de cana",2490,1990)],
    "salgados":[("Combo coxinhas e salgados + refrigerante","Combo coxinhas e salgados variados com refrigerante",3790,2990)],
    "acai":[("Combo 2 açaís com frutas","Combo açaí e frutas, dois copos",3990,3290)],
    "sorveteria":[("Combo sorvetes com coberturas","Combo sorvetes variados e cobertura",3290,2690)],
    "cafeteria":[("Combo café e croissant","Combo café e croissant",2490,1990)],
    "padaria":[("Combo café e croissant","Combo café e croissant",2490,1990)],
    "confeitaria":[("Combo doces: brownie, bolo e brigadeiros","Combo bolo de chocolate, brownie e brigadeiros",4290,3490)],
    "chocolateria":[("Combo doces: brownie, bolo e brigadeiros","Combo bolo de chocolate, brownie e brigadeiros",4290,3490)],
    "bebidas-e-distribuidoras":[("Combo cervejas geladas Skol + Brahma + Heineken","Combo cervejas Skol, Brahma, Heineken geladas em balde",4490,3790)],
    "supermercado":[("Cesta de compras econômica","Cesta de compras com arroz, feijão, macarrão e leite",5490,4690)],
    "mercearia":[("Cesta econômica do dia","Cesta de compras com arroz, feijão, macarrão e leite",3990,3490)],
    "pet-shop":[("Kit pet: ração, petisco e brinquedo","Kit de produtos pet: ração, petisco e brinquedo",8990,7490)],
    "perfumaria":[("Kit presente de cosméticos","Kit presente de cosméticos",6990,5490)],
    "papelaria":[("Kit escolar: caderno e canetas","Kit papelaria com caderno e canetas",3990,3290)],
}
MEAL_SEGS={"restaurante","comida-brasileira","marmitaria","comida-regional"}
MEAL_COMBO=("Combo almoço completo + Coca-Cola","Combo refeição brasileira: prato executivo, feijão, arroz e Coca-Cola",3990,3290)
FOOD_SEGS=set(PROFILES_BY_SEG)-{"bebidas-e-distribuidoras","supermercado","mercearia","acougue","hortifruti","conveniencia","pet-shop","veterinaria","drogaria","higiene-e-limpeza","perfumaria","eletronicos","papelaria","presentes-e-flores","brinquedos","roupas-e-calcados","utilidades-domesticas","esportes-e-lazer","artesanato","ferragens-e-construcao","autopecas"}
def real_photo(name, real):
    k=norm(name)
    if k not in BRAND_KEYS: return ""
    brand=next((x for x in ("coca cola","skol","brahma","heineken","guarana antarctica","pepsi","red bull","agua mineral") if x in k),"")
    size=next((x for x in ("350","330","250","500","2 l") if x in k),"")
    if not brand or not size:return ""
    for p in real:
        rn=norm(p.get("name","")); compact=rn.replace(" ","")
        if brand.replace(" ","") not in compact or size.replace(" ","") not in compact or not p.get("img"):continue
        if any(word in rn.split() for word in ("zero","cafe","sem","black")) and "zero" not in k:continue
        if any(word in rn.split() for word in ("fd","fardo","cx","caixa","combo","pack","kit")):continue
        if "lata" in k and any(word in rn.split() for word in ("garrafa","long","neck")):continue
        return p["img"]
    return ""

def get_photo(name, seg, real, is_combo=False):
    k=norm(name)
    if is_combo:
        combos=COMBOS.get(seg) or ([MEAL_COMBO] if seg in MEAL_SEGS else [])
        if combos:
            art=P.get(norm(combos[0][1]),"")
            if art:return art
        k=re.sub(r"^(?:combo|kit) ","",k)
    k=re.sub(r"^kit ","",k)
    if k in RENAME:k=norm(RENAME[k])
    k=re.sub(r" (?:linha especial|especial|familia)$","",k)
    if k=="suco natural 300 ml": k=norm(JUICE)
    if k=="refrigerante guarana":k=norm(GUARANA)
    if k=="agua com gas":k=norm(WATER)
    if k=="agua mineral 500 ml": k=norm(WATER)
    if k in BRAND_KEYS:
        original=real_photo(BRAND_KEYS[k],real)
        if original:return original
    if P.get(k):return P[k]
    # Use an exact, already public catalogue photo when it exists.
    for p in real:
        if norm(p.get("name","")).replace(" ","")==k.replace(" ","") and p.get("img"):return p["img"]
    return ""

def make_stores(source, real):
    stores=deepcopy(source)
    for s in stores:
        seg=s["seg"]
        rank=int(s["id"].rsplit("-",1)[-1])
        for p in s["products"]:
            old=p["name"]
            rename=RENAME.get(norm(old))
            if rename:
                p["legacy_name"]=old
                p["name"]=rename
                p["cat"]="Cervejas" if rename in (SKOL,BRAHMA,HEINEKEN,HEIN_CAN) else "Energéticos" if rename==REDBULL else "Bebidas não alcoólicas" if rename==WATER else "Refrigerantes"
                p["cold"]=True
            p["visual_img"]=get_photo(p["name"],seg,real,bool(p.get("combo")))
            if p.get("combo") and not p.get("promo"):
                p["promo"]=round(p["price"]*.86)
        existing={norm(p["name"]) for p in s["products"]}
        brands=BRANDS if seg in ("bebidas-e-distribuidoras","conveniencia","supermercado","mercearia") else BRANDS[:4] if seg in FOOD_SEGS else []
        for name,price,promo in brands:
            if norm(name) in existing:continue
            cat="Cervejas" if name in (SKOL,BRAHMA,HEINEKEN,HEIN_CAN) else "Energéticos" if name==REDBULL else "Bebidas não alcoólicas" if name==WATER else "Refrigerantes"
            s["products"].append(dict(name=name,cat=cat,price=price+(rank-1)*30,promo=promo+(rank-1)*30 if rank!=3 else 0,combo=False,cold=True,visual_img=get_photo(name,seg,real)))
            existing.add(norm(name))
        combos=COMBOS.get(seg) or ([MEAL_COMBO] if seg in MEAL_SEGS else [])
        for name,asset,price,promo in combos:
            name=name.strip().capitalize() if name.startswith(" ") else name.strip()
            if norm(name) in existing:continue
            s["products"].append(dict(name=name,cat="Combos",price=price+(rank-1)*200,promo=promo+(rank-1)*200,combo=True,visual_img=P.get(norm(asset),"")))
            existing.add(norm(name))
        # The first branch gets a facade, the two other branches get different representative
        # catalog photography. Each of the 159 fictional shops gets a photo instead of initials.
        profile_name=PROFILES_BY_SEG[seg]
        avatar=A.get(norm(profile_name),"")
        alternate=A.get(norm(profile_name+f" #{rank}"),"")
        representative=s["products"][min(rank-1,3)].get("visual_img","")
        s["visual_avatar"]=avatar if rank==1 and avatar else alternate or representative or avatar
        s["visual_cover"]=COVERS.get(seg,"")
    return stores
