"""Notícias de granizo do mundo todo pelo GDELT, que lê jornais de quase todos os países e publica um arquivo aberto a cada 15 minutos.

As regras são fixas, por idioma, sem IA. Guarda só título, link, veículo e lugar. O texto da matéria não é lido nem armazenado.
"""
import hashlib, html, io, re, zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from . import gazeta
from .lugares import achar_cidades, simples
from .mundo import UTC, pais_do_ponto, pais_fips, pedra_mm
from .rede import baixar

UF_EUA = dict(p.split(":") for p in """Alabama:AL|Alaska:AK|Arizona:AZ|Arkansas:AR|California:CA|Colorado:CO|Connecticut:CT|Delaware:DE|Florida:FL|Georgia:GA|Hawaii:HI|Idaho:ID|Illinois:IL|Indiana:IN|Iowa:IA|Kansas:KS|Kentucky:KY|Louisiana:LA|Maine:ME|Maryland:MD|Massachusetts:MA|Michigan:MI|Minnesota:MN|Mississippi:MS|Missouri:MO|Montana:MT|Nebraska:NE|Nevada:NV|New Hampshire:NH|New Jersey:NJ|New Mexico:NM|New York:NY|North Carolina:NC|North Dakota:ND|Ohio:OH|Oklahoma:OK|Oregon:OR|Pennsylvania:PA|Rhode Island:RI|South Carolina:SC|South Dakota:SD|Tennessee:TN|Texas:TX|Utah:UT|Vermont:VT|Virginia:VA|Washington:WA|West Virginia:WV|Wisconsin:WI|Wyoming:WY""".split("|"))
BASE = "https://data.gdeltproject.org/gdeltv2/"
# Filtro rápido, antes de separar as colunas. "Grad" e "град" são também cidade, grau e foguete: as regras abaixo resolvem.
RAPIDO = re.compile(r"\bhail(?:storms?|stones?)?\b|graniz|pedrisco|calamarsa|saraiva|\bgr[êe]l(?:e|ons?)\b|grandin|hagel|\bgrad(?:em|u|a|om|obici\w*)?\b|\bjég(?:es|ver|kár)|krupobit|\bkroup|\bkrúp|\btu[čc][aeiu]\b|\btoč[aeo]\b|градушк|\bград|χαλάζ|χαλαζ|\bdolu\b|\bhagl|\brakei|\braekuur|\brahe|\bkruš|\bkrusa", re.I)

# idioma: (granizo, contexto obrigatório ou None, pode cair, não é o fato, prova de que caiu)
# Tudo comparado sem acento e em minúsculas. Na dúvida, a notícia aparece na lista mas não vira ponto no mapa.
R = lambda t: re.compile(t) if t else None
REGRAS = {k: tuple(R(x) for x in v) for k, v in {
    "eng": (r"\bhail(?:storms?|stones?)\b|\bhail\b(?! (?:mary|the|to|from|caesar|as|a|an|his|her|their|new|victory|fellow|satan|hydra|state|mail)\b)",
            r"hailst|storm|weather|damag|\bwinds?\b|\brain|thunder|tornado|snow|golf|baseball|softball|tennis|\beggs?\b|\bsize|inch|\d ?cm\b|roof|\bcars?\b|vehicle|crops?|farm|orchard|pound|pelt|batter|forecast|warning|severe|lightning|flood|\bice\b|twister|cyclone|fell|falls?\b",
            r"\b(?:set for|what to know|when |timeline|impact day|late-night|tonight|this week|coming|loom\w*|braces|days ahead|may|might|could|can|will|expected|expect|forecast\w*|possible|potential\w*|threat\w*|risk\w*|warn\w*|watch|outlook|chance|alert\w*|likely|prepare|brace|ahead|tomorrow|tonight's|bring(?:ing)?|predict\w*|advisory|headed|heading|on the way|in store|next week)\b",
            r"\b(?:all hail|to replace|insur\w+|claims?|deductible|lawsuit|roofing|shingles?|contractors?|repairs?|years? ago|anniversary|remember\w*|history|study|research\w*|scientists?|how to|why |what is|explain\w*|guide|tips|solar|stocks?|shares|earnings|market|compensation|relief|aid|grant|assess\w*|net(?:s|ting)|cannons?|season|recovery|rebuild\w*|months? (?:after|later)|weeks? (?:after|later)|bullets?|gunfire|critics|record-breaking \d{4}|car sale|dealership|sale|scam\w*|hail mary|movie|album|band)\b",
            r"""\b(?:hits?|pound\w*|pelt\w*|batter\w*|slam\w*|damaged|damages|smash\w*|sees?|saw|reported|reports|left|leaves|cover(?:s|ed)|falls?|fell|fallen|brings?|brought|dump\w*|destroy\w*|shatter\w*|clean(?:ing)?[ -]?up|aftermath|drops?|dropped|strikes?|struck|sweeps?|swept|ripp?\w*|wreck\w*|lash\w*|blanket\w*|devastat\w*|dents?|dented|injur\w*|hammer\w*|unleash\w*)\b"""),
    "spa": (r"\bgranizad(?:a|as)\b|\bgranizo\b|\bpedrisco\b", None,
            r"\b(?:se acerca\w*|aproxim\w*|provocaran?|en alerta|que esperar|clima de hoy|pronto|ingresa\w*|anticipan|continua\w*|habria|alerta|alertas|pronostic\w*|preve\w*|previs\w*|posib\w*|podria\w*|puede\w*|riesgo|aviso\w*|advierte\w*|espera\w*|probab\w*|manana|se vien\w*|llega\w*|habra|caera\w*|amenaza\w*|seguira\w*|continuar\w*|sigue\w*|anuncia\w*|emite\w*|vigente|rige|smn|aemet|proxim\w*|traera|dejara)\b",
            r"\b(?:segur\w+|indemniz\w*|ayudas?|asistencia|pide auxilio|volvera|reabr\w*|cosecha|apoyo\w*|como proteger\w*|que es|por que|consejos|recomendaciones|historia|aniversario|anos|recuerd\w*|malla\w*|antigranizo|canon\w*|estudio|cientific\w*|agroseguro|perit\w*|subsidi\w*|emergencia agropecuaria|receta|limon|helad\w*|bebida|balance|hace un ano|meses|reclam\w*|creditos?|campana)\b",
            r"""\b(?:cae|cayo|cayeron|caen|caida de|azot\w+|golpe\w+|sorprend\w+|dejo|dejaron|deja|dejan|provoco|provocaron|provoca|caus\w+|dana|danan|dano|danos|danad\w+|destr\w+|afect(?:o|a|an|aron)\w*|cubr\w+|report\w+|registr\w+|colaps\w+|inund\w+|tras|castig\w+|arras\w+|trajo|rompi\w+|impresionante|imagenes|asi (?:cayo|fue)|activa|descarg\w+|sacud\w+|evacuad\w*|pinta\w*|vist(?:e|io)\w*|impact\w+|consecuencias|estragos|abollad\w*)\b|^(?:fuerte |intensa |tremenda |inusual |severa )?(?:granizada|lluvia de granizo|tormenta de granizo) en\b"""),
    "por": (r"\bgranizo\b|chuva de saraiva|\bsaraivada\b", None,
            r"\b(?:sob (?:perigo|alerta)|perigo potencial|nesta semana|nos proximos|aproxima\w*|pode(?:m|ra|rao|ria)?|deve(?:m|ra|rao)?|risco|previs\w+|preve(?:em)?|possibilidade|chances?|alertas?|avisos?|esperad[oa]s?|vai|vao|proxim[oa]s?|tera|terao|tendencia|amanha|ameac\w+|emite\w*|atencao)\b",
            r"\b(?:segur\w+|indeniza\w+|auxilio|ajuda|apoio|decret\w+|como (?:proteger|evitar|funciona)|entenda|saiba|por que|historico|ha \d+ anos|antigranizo|canhao|telhas|doac\w+|fgts|meses|balanco|reconhec\w+|recorde|estudo|perdas|agro\w*|linha de credito)\b",
            r"""\b(?:atinge\w*|atingi\w*|cai|caiu|cairam|provoc(?:a|am|ou|aram)|caus(?:a|am|ou|aram)|castig\w+|danific\w+|destelh\w+|destr(?:oi|oem|uiu|uiram)|deix(?:a|am|ou|aram)|assust\w+|surpreend\w+|cobr(?:e|iu|iram)|quebr\w+|arranc\w+|registr\w+|estragos?|danos|prejuizos?|afet\w+)\b"""),
    "fra": (r"\bgrel(?:e|ons?)\b", r"^(?!.*intestin)", r"\b(?:ce (?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)|week-end|vers une|vigilance|alerte\w*|previsions?|risques?|attendu\w*|prevu\w*|menace\w*|possible\w*|pourrai\w*|demain|meteo france|va |vont|arrive\w*|meteo du)\b",
            r"\b(?:assur\w+|indemnis\w*|bondi|millions|comment|pourquoi|filets?|canons?|aide\w*|anti-?grele|ans apres|souvenir|histoire|etude|carrossi\w*|debosselage|arnaque\w*|mois apres|catastrophe naturelle|toitures? a|reparation\w*|voie\w* greles?)\b", r"""\b(?:frapp\w+|touch\w+|ravag\w+|degats|tombe\w*|caus\w+|detrui\w*|abatt\w*|violent\w*|sinistr\w+|gros(?:se)?s? comme|apres|s'est abattu\w*|impact\w+|devast\w+)\b"""),
    "ita": (r"\bgrandin(?:e|ata|ate)\b", r"grandin", r"\b(?:aprono|settimana|lunedi 2|martedi 2|poi (?:torna|arriva|aria|cambia)|temperature in|instabil\w*|allerta|previsioni|rischio|possibil\w*|attes\w*|in arrivo|arriva\w*|meteo|domani|previst\w*|potrebbe\w*|weekend)\b",
            r"\b(?:assicura\w+|risarciment\w*|proteste?|legge|conto dei danni|come|perche|reti|antigrandine|rimbors\w*|anni fa|ristori|contribut\w*|stato di calamita|bando|studio|levabolli|scudetto|mesi)\b", r"""\b(?:colpi\w+|danni|danneggi\w*|imbianc\w+|devast\w+|distrutt\w*|violenta grandinata|grandinata (?:a|su|sul\w*|nel\w*|in)|si abbatt\w+|cadut\w+|cade|paura|ginocchio|flagell\w+|accumuli|frana|smottament\w*|travolg\w*|strage|sorpres\w*)\b"""),
    "deu": (r"\bhagel(?:korn|korner|schlag|sturm|schauer|schaden|unwetter|gewitter|massen|walze|zug|decke|front|zelle|regen)?\w*|\bhagelt\b",
            r"hagel(?:k|schl|st|sch|un|ge|m|w|z|d|f|r)|unwetter|gewitter|sturm|regen|schnee|blitz|zentimeter|\bcm\b|delle|dach|auto|wetter|starkregen|ernte|feuerwehr|uberschwemm|tennis|golf|orkan|boen|superzelle",
            r"\b(?:unwetterwarnung|unwettergefahr|livekarte|radar|petto|bringt|bringen|nachste\w*|aktuell|ticker|bevor|ortlich|wochenende|warn\w*|vorhersage|drohen\w*|droht|moglich\w*|erwartet\w*|gefahr\w*|prognose|konnte\w*|wetterbericht|achtung|morgen|kommt|kommen|zieht auf|im anmarsch|alarm\w*|risiko|dwd|wird|werden)\b",
            r"\b(?:versicher\w*|aktien?|millionen\w*|reguliert|kritik|vorwurf\w*|absagen|niederlage\w*|kugelhagel|bombenhagel|geschosshagel|gegentor\w*|hagelabwehr|hagelflieger|hagelnetz\w*|jahre\w*|forsch\w*|studie|warum|wie |tipps|bilanz|gutachter|dellendoktor|reparatur\w*|dieter|christine|nikolaus|schrot\w*|kritik|monate|entschadigung|hilfsfonds|solar\w*|spenden)\b|hagelt es (?!stein|korn|eis)", r"""\b(?:richt\w+|beschadig\w*|zerst\w*|schaden|sorgte?\w*|trafe?n?|getroffen|fiel(?:en)?|gefallen|fegt\w*|wute\w*|tobt\w*|verursacht\w*|(?:feuerwehr)?einsatz\w*|uberschwemm\w*|verwust\w*|extremes? unwetter|zogen uber|zog uber|hinterl\w+|uberrascht\w*|verletzt\w*|hagelschaden|hagelten?|hagelt)\b"""),
    "nld": (r"\bhagel(?:bui\w*|stenen|steen|schade|storm|korrels?)?\b", r"hagel(?:b|s|k)|onweer|storm|bui|regen|wind|schade|centimeter|weer", r"\b(?:vandaag|weekend|waarschuw\w*|code|verwacht\w*|kans|mogelijk|knmi|kmi|morgen|kan|kunnen|risico|voorspel\w*|op komst)\b",
            r"\b(?:verzeker\w*|hagelslag|kritiek|kogels?|jaar|hoe|waarom|schadeherstel|uitdeuk\w*|jacht|patro\w*)\b", r"""\b(?:schade|viel|vielen|gevallen|trof|getroffen|beschadigd|ravage|richt\w*|bedekt\w*)\b"""),
    "pol": (r"\bgrad(?:u|em|zie|y)?\b|\bgradobici\w*", r"burz|ulew|wich|nawalnic|dach|szkod|strazac|pogod|imgw|wielkosc|samochod|aut\b|spadl|deszcz|pioru|gradobic|zniszcz|upraw|sad|centymetr|jajk|zywiol", r"\b(?:gdzie jest|radar|na zywo|pogoda na|synopty\w*|weekend|w (?:poniedzialek|wtorek|srode|czwartek|piatek|sobote|niedziele)|ostrzez\w*|prognoz\w*|moze|moga|zapowiad\w*|alert\w*|spodziewan\w*|nadchodz\w*|nadciag\w*|uwaga|mozliw\w*|jutro|rcb|stopni\w*|bedzie|beda)\b",
            r"\b(?:odszkodowan\w*|ubezpiecz\w*|goli|bramek|pytan|krytyk\w*|kul|rakiet\w*|wyrzutni\w*|ukrain\w*|rosj\w*|lat temu|jak |dlaczego|kar|medal\w*|punktow|dotacj\w*|suszy|pomoc\w*|wniosk\w*|miesi\w*)\b", r"""\b(?:przesz\w+|przetoczy\w+|spad\w+|zniszcz\w+|uszkodz\w+|sypn\w+|powalon\w+|szkod\w+|bialo|interwenc\w+|nawiedzi\w+|pozrywa\w+|zasypa\w+|wybi\w+)\b"""),
    "ces": (r"\bkroup(?:y|ami|ach)?\b|\bkrupobit\w*", None, r"\b(?:dorazi|pozor|sledujte|cekejte|mapa|vikend|vystrah\w*|varov\w*|muze|mohou|hroz\w*|predpove\w*|ocekava\w*|chmu|zitra|prijd\w*|varuj\w*|riziko|bude|budou)\b", r"\b(?:pojist\w*|recept\w*|zabijack\w*|jak |proc|kuba|uvar\w*|let|vareni|houb\w*|jecn\w*|polevk\w*|zdrav\w*|mesic\w*)\b", r"""\b(?:padal\w*|zasahl\w*|nicil\w*|napada\w*|polaman\w*|uvezn\w*|skod\w*|prohnal\w*|poskod\w*|rozbi\w*|zasypal\w*)\b"""),
    "slk": (r"\bkrup(?:y|ami|ach|obit\w*)?\b", r"burk|krupobit|dazd|vietor|skod|shmu|centimet|auta|strech|padal|pocasi", r"\b(?:pridu|cakajte|vystrah\w*|varuj\w*|mozu|moze|hroz\w*|predpove\w*|ocakava\w*|shmu|zajtra|pozor|budu|bude)\b", r"\b(?:poist\w*|uroda|recept\w*|ako |preco|rokov|mesiac\w*)\b", r"""\b(?:padal\w*|zasiahl\w*|ochromil\w*|polaman\w*|skod\w*|poskod\w*|napada\w*|prehnal\w*|rozbi\w*)\b"""),
    "hun": (r"\bjegeso\w*|\bjegver\w*|\bjegkar\w*|\bjegdarab\w*", None, r"\b(?:torhet\w*|lehetseges|szamithat\w*|kiserhet\w*|tarolhat\w*|idojaras|mutatjuk|riaszt\w*|figyelmeztet\w*|varhato\w*|johet\w*|veszely\w*|elorejelz\w*|holnap|lehet|jon|erkez\w*|hungaromet|omsz|csaphat\w*)\b", r"\b(?:biztosit\w*|jegkarmersek\w*|jegkarmerseklo\w*|karenyhit\w*|hogyan|miert|eve|kartalanit\w*|palyazat\w*|honap\w*)\b", r"""\b(?:esett|lecsapott|elver\w*|vert\w*|pusztit\w*|karok\w*|kart|tombolt|letarol\w*|hullott|zudult|boritott\w*|okozott|tort\w*)\b"""),
    "ron": (r"\bgrindin\w+", None, r"\b(?:cum va fi|cod|avertiz\w*|prognoz\w*|alert\w*|anm|vor|va|posibil\w*|asteapt\w*|maine|vreme\w*|meteo\w*|urmeaza|vin)\b", r"\b(?:asigur\w*|despagub\w*|antigrindin\w*|rachet\w*|cum |de ce|ani|fermieri\w*|studiu|luni)\b", r"""\b(?:cazut\w*|lovit\w*|distrus\w*|pagube\w*|afectat\w*|acoperit\w*|prapad\w*|facut|spart\w*)\b"""),
    "bul": (r"\bградушк\w*", None, r"\b(?:вещаят|вещае|започва|идва\w*|връхлит\w*|времето|предупрежд\w*|прогноз\w*|очаква\w*|опасност\w*|възможн\w*|жълт\w*|оранжев\w*|код|утре|нимх|риск|може)\b", r"\b(?:застрахов\w*|обезщет\w*|защо|как |години|ракет\w*|борба\w*|противоградов\w*|помощ\w*|месец\w*)\b", r"""\b(?:падна\w*|удари\w*|унищож\w*|порази\w*|щети|изби\w*|нанесе\w*|помля\w*|опустош\w*|потрош\w*)\b"""),
    "rus": (r"\bград(?:а|ом|обити\w*)?\b", r"ливн|ливен|гроз|дожд|урага|ветер|ветр|шторм|непогод|стихи|размером|крупн|выпал|побил|машин|авто|крыш|урожа|теплиц|сантиметр|голуб|яйц", r"\b(?:накроет|испортится|обрушатся|обрушится|погода|вновь придут|опять|местами|неделе|ожида\w*|прогноз\w*|предупре\w*|возмож\w*|синоптик\w*|мчс|завтра|обеща\w*|надвига\w*|будет|будут|придет|придут|опасност\w*|грозит)\b",
            r"\b(?:обстрел\w*|рсзо|ракет\w*|всу|установ\w*|град[оа]в\w*|снаряд\w*|страхов\w*|китеж|ущерб возмест\w*|почему|как |лет назад|пуль|критики|вопросов|компенсац\w*|месяц\w*)\b|«град", r"""\b(?:выпал\w*|обрушил\w*|прошел|прошла|прошли|побил\w*|уничтож\w*|поврежд\w*|повредил\w*|накрыл\w*|засыпал\w*|ущерб\w*|зафиксирован\w*|последств\w*|разбил\w*|пострада\w*)\b"""),
    "ukr": (r"\bград(?:у|ом|обит\w*)?\b", r"злив|гроз|дощ|ураган|вітер|вітр|вітром|негод|шторм|стихі|стихи|розмір|випав|побив|авто|дах|врожа|посів|буревi|бурев", r"\b(?:накриють|накриє|накрие|погода|чекати|прогріє|області|синоптики|сьогодні|очіку\w*|очику\w*|прогноз\w*|попередж\w*|можлив\w*|синоптик\w*|завтра|дснс|буде|будуть|рівень|жовт\w*|небезпек\w*)\b",
            r"\b(?:обстріл\w*|обстрил\w*|рсзв|рсзо|ракет\w*|окупант\w*|ворог\w*|росіян\w*|армія|удар\w*|снаряд\w*|страхув\w*|чому|як |років|рокив|компенсац\w*|місяц\w*)\b|«град", r"""\b(?:випав\w*|пройшов|пройшла|побив\w*|знищи\w*|пошкод\w*|накрив|накрила|засипа\w*|наслідк\w*|наслидк\w*|наробив\w*|розбив\w*|постражда\w*)\b"""),
    "srp": (r"\bgrad(?:a|om)?\b|\bград(?:а|ом)?\b", r"nevreme\w*|nevrijeme\w*|oluj|pljus|usev|usjev|velicin|protivgrad|vocnja|летин|невреме|олуј|пљус|усев|величин|воћњак|led\b", r"\b(?:prete|prети|ovde ce|spremite|gde ce|krenule|na udaru|stizu|menja se|pasce|претe|upozor\w*|prognoz\w*|najav\w*|moguc\w*|rhmz|ocek\w*|sutra|stize|alarm\w*|narandzast\w*|упозор\w*|прогноз\w*|најав\w*|могућ\w*|рхмз|очек\w*|сутра|стиже)\b", r"\b(?:osigur\w*|protivgradn\w*|gradonacel\w*|raket\w*|centar grada|zasto|kako|godin\w*|subvenc\w*|против\w*|осигур\w*)\b", r"""\b(?:pao|padao|pala|padala|pogodi\w*|nanel\w*|naneo|stet\w*|unisti\w*|polomi\w*|napravi\w*|pobele\w*|protutnja\w*|pustos\w*|обрушио|пао|падао|погоди\w*|уништи\w*|штет\w*)\b"""),
    "hrv": (r"\btuc[aeu]\b|\bledenic\w*", r"nevrijeme|oluj|pljus|usjev|velicin|auto|krov|vinograd|vocnj|ledenic|jaj|steta|stet|nabijel", r"\b(?:spremite|nad nama|gdje ce|na udaru|moguca|upozor\w*|prognoz\w*|najav\w*|moguc\w*|dhmz|ocek\w*|sutra|stize|alarm\w*|narancast\w*|crveno)\b", r"\b(?:osigur\w*|obran\w* od|policij\w*|klub\w*|navijac\w*|zasto|kako|godin\w*|mladic\w*|noz\w*)\b", r"""\b(?:pala|padala|pogodi\w*|stet\w*|unisti\w*|poharal\w*|zabijel\w*|razbi\w*|izresetal\w*)\b"""),
    "slv": (r"\btoc[aeo]\b", r"neurj|nevihta|nevihte|debel|skod|vihar|avto|streh|pridelk|sadovnj|naliv", r"\b(?:na udaru|danes|bodo|obeta\w*|opozor\w*|napoved\w*|mozn\w*|arso|jutri|pricak\w*|bo|bodo)\b", r"\b(?:zavarova\w*|kako|zakaj|let|obramb\w*|proti toci|mreze)\b", r"""\b(?:padala|klesti\w*|skod\w*|unici\w*|zajel\w*|poskod\w*|pustos\w*|razbi\w*|po neurju)\b"""),
    "ell": (r"\bχαλαζ\w*", None, r"\b(?:μεχρι|αποψε|απογευμα|ποιες περιοχες|επιφυλακη|για μερες|κλεαρχος|κολυδας|συμφωνα|τριτη|δευτερα|τις επομενες|χριστουγενν\w*|μαρουσακης|προειδοποι\w*|εκτακτο|δελτιο|αναμεν\w*|προβλεψ\w*|προγνωση|καιρος|ερχ\w*|κινδυν\w*|εμυ|αυριο|επιδεινωση|θα|112)\b", r"\b(?:ελγα|δηλωσ\w*|καλουνται|αποζημιω\w*|ασφαλ\w*|πως|γιατι|χρονια|αντιχαλαζ\w*|ενισχυσ\w*|μηνες)\b", r"""\b(?:επεσε|επληξ\w*|ζημι\w*|καταστρ\w*|καταστροφ\w*|σαρωσ\w*|τσακισ\w*|ανοιξαν|ασπρισ\w*|χτυπησ\w*|πλημμυρ\w*|εντυσ\w*)\b"""),
    "tur": (r"\bdolu (?:yag\w*|firtina\w*|hasar\w*|vurdu|afet\w*|etkili|felaket\w*|tane\w*)|\bdolu(?:ya|dan|nun|yla)\b", None, r"\b(?:hava durumu|bugun|uyar\w*|bekleniyor|meteoroloji\w*|tahmin\w*|geliyor|dikkat|olasi|yarin|sari kod\w*|turuncu|risk\w*)\b", r"\b(?:sigorta\w*|tarsim|dolu dolu|nasil|neden|yil\w*|destek\w*|ay sonra)\b", r"""\b(?:vurdu|zarar\w*|hasar\w*|etkili oldu|yagdi|sonrasi|beyaza|nedeniyle|perisan|sirasinda|burundu|burudu)\b"""),
    "cat": (r"\bcalamarsa\w*|\bpedregad\w*|\bpedra seca", r"calamars|pedregad", r"\b(?:avis\w*|alerta\w*|previs\w*|risc|possib\w*|dema|protecci\w*|podria\w*)\b", r"\b(?:asseguran\w*|agrosseguranc\w*|com |per que|anys|indemnitz\w*|ajuts?)\b", r"""\b(?:cau|caiguda|caigut|sorpren\w*|danys|afect\w*|destr\w*|deixa\w*|cobr\w*)\b"""),
    "swe": (r"\bhagel(?:skur\w*|storm\w*|korn\w*|ovader\w*)?\b", r"hagel(?:s|k|o)|ovader|ask|storm|regn|vind", r"\b(?:varn\w*|smhi|prognos\w*|risk|kan|vantas|imorgon)\b", r"\b(?:forsakring\w*|ar sedan|varfor|hur|kritik|jakt|patron\w*|gevar)\b", r"""\b(?:skad\w*|foll|fallit|drabb\w*|traff\w*|forstor\w*)\b"""),
}.items()}
REGRAS["bos"] = REGRAS["hrv"]
REGRAS["glg"] = REGRAS["spa"]
# Título só com adjetivo e retrospecto não é ocorrência do dia, em nenhuma língua.
ANO_VELHO = re.compile(r"\b(?:19\d\d|20[01]\d|202[0-5])\b")


def limpar_titulo(t):
    t = re.sub(r"\s+", " ", html.unescape(html.unescape(t))).strip()
    # tira o nome do jornal no fim: "Granizada en X - La Nación | Noticias de Y"
    for corte in (r"(.{28,}?)\s+(?:\||»|::|ᐉ)\s.*$", r"(.{28,}?)\s+[–—-]\s+(?:Peri[oó]dico|Diario|El Sol de|Noticias|News|Jornal|Portal)\b.*$", r"(.{28,}?)\s+[–—-]\s+[^–—]{2,45}$"):
        m = re.match(corte, t)
        t = m.group(1) if m else t
    return t[:220]


def classificar(titulo, lingua):
    """'caiu', 'previsao', 'outro' (fala de granizo, mas não do fato do dia) ou None (não é sobre granizo)."""
    if lingua not in REGRAS:
        return None
    termo, contexto, futuro, fora, prova = REGRAS[lingua]
    s = re.sub(r"\b(?:posibles?|possive(?:l|is)|possibles?|possibil[ei]|un presunto) tornados?", "tornado", simples(titulo))      # a dúvida é do tornado, não do granizo
    if not termo.search(s) or contexto and not contexto.search(s):
        return None
    if lingua == "eng" and re.search(r"\ball hail\b|\bhails\b|\bhailed\b|hail mary", s):
        return None
    if lingua == "deu" and re.search(r"(?:kugel|bomben|geschoss|raketen|pfeil)hagel|hagelt\w* (?:es )?(?:\w+ )?(?:kritik|absagen|spott|buh\w*|vorwurfe|gegentore|proteste|strafen|karten|niederlagen)|\b(?:dieter|christine|nikolaus|frau|herr) hagel", s):
        return None
    if lingua in ("rus", "ukr") and fora.search(s) and re.search(r"обстр|рсз|ракет|всу|окуп|ворог|снаряд|«град|удар", s):
        return None
    if lingua == "deu" and "hagelstadt" in s:
        return None
    # "Град" no meio da frase com maiúscula é foguete ou nome de cidade; granizo vem em minúscula
    citados = re.findall(r"\b(?:[Gg]rad|[Гг]рад)\w{0,2}\b", titulo)
    if lingua in ("rus", "ukr", "srp", "pol") and citados and all(w[0].isupper() for w in citados) and not titulo.startswith(citados[0]):
        return None
    if lingua == "srp" and re.search(r"\b(?:evropski|glavni|kao|као|kroz|nas|ceo|ovaj|veliki|u|na|за|кроз|цео|овај) (?:grad|град)|(?:grad|град)\w* (?:pun|u haos|duhov|духов)|centr\w+ grad", s):
        return None                                                     # "grad" também é cidade
    if lingua in ("hrv", "bos") and re.search(r"navijac|masovn|policij|noz|mladic", s):      # tuča também é briga
        return None
    if fora.search(s) or ANO_VELHO.search(s):
        return "outro"
    if futuro.search(s):
        return "previsao"
    return "caiu" if prova.search(s) else "outro"


def lugares(campo):
    """Coluna V2Locations do GDELT: tipo#nome#país FIPS#adm1#adm2#lat#lon#id#posição."""
    r = []
    for x in campo.split(";"):
        c = x.split("#")
        if len(c) < 8 or not c[5] or not c[6]:
            continue
        try:
            r.append({"tipo": int(c[0]), "nome": c[1], "pais": pais_fips(c[2]), "adm": c[3], "lat": float(c[5]), "lon": float(c[6])})
        except ValueError:
            continue
    return r


DOMINIO = {"uk": "GB", "eu": None, "tv": None, "io": None, "me": None, "co": None, "ai": None, "fm": None, "cc": None, "to": None}
SO_UM_PAIS = {"ell": "GR", "hun": "HU", "pol": "PL", "ces": "CZ", "slk": "SK", "bul": "BG", "tur": "TR", "ron": "RO", "slv": "SI", "hrv": "HR", "srp": "RS", "bos": "BA", "ukr": "UA", "ita": "IT", "cat": "ES", "swe": "SE"}


# País escrito no título vale mais que o país do jornal.
PAIS_NO_TITULO = {**{k: v for v, ks in {"AR": "argentina", "MX": "mexico mexiko messico mexique", "BR": "brasil brazil brasilien bresil brasile", "UY": "uruguay uruguai", "PY": "paraguay paraguai", "CL": "chile", "ES": "espana spain spagna spanien espagne espanha",
                  "US": "eeuu usa", "DE": "alemania germany deutschland germania allemagne alemanha", "FR": "francia france frankreich franca", "IT": "italia italy italien italie", "PT": "portugal", "BO": "bolivia", "PE": "peru", "CO": "colombia", "EC": "ecuador"}.items() for k in ks.split()}}
HISPANICOS = set("AR BO CL CO CR CU DO EC ES GT HN MX NI PA PE PR PY SV US UY VE".split())


def escolher_lugar(titulo, locais, veiculo, lingua):
    """Só vira ponto no mapa a cidade escrita no título. Sem ela, a notícia fica com a região ou o país."""
    fim = veiculo.rsplit(".", 1)[-1]
    do_site = DOMINIO.get(fim, fim.upper() if len(fim) == 2 else None) or SO_UM_PAIS.get(lingua)
    conta = Counter()
    for l in locais:
        conta[pais_do_ponto(round(l["lat"], 2), round(l["lon"], 2)) or l["pais"]] += 1 if l["tipo"] == 1 else 2
    ordem = [p for p, _ in conta.most_common()]
    maior = max(conta.values(), default=0)
    if do_site and (conta[do_site] * 2 >= maior or lingua in SO_UM_PAIS and maior <= 2):       # empate ou quase: vale o país do jornal
        ordem = [do_site] + [p for p in ordem if p != do_site]
    elif do_site and do_site not in ordem:
        ordem.append(do_site)
    cidades, regiao = gazeta.achar(titulo, ordem[:4])
    if cidades:
        return cidades, regiao, cidades[0]["pais"]
    citado = next((PAIS_NO_TITULO[p] for p in re.findall(r"[a-z]+", simples(titulo)) if p in PAIS_NO_TITULO), None)
    # EUA não estão no cadastro de cidades: usa a cidade que o GDELT marcou, se ela estiver escrita no título
    s = simples(titulo)
    for l in locais:
        nome = simples(l["nome"].split(",")[0]).strip()
        if l["tipo"] == 3 and len(nome) >= 5 and nome not in gazeta.COMUNS and re.search(rf"(?<!\w){re.escape(nome)}(?!\w)", s):
            partes = [x.strip() for x in l["nome"].split(",")]
            return [{"lugar": partes[0], "uf": UF_EUA.get(partes[1], partes[1]) if len(partes) > 1 else "", "lat": l["lat"], "lon": l["lon"], "pais": "US"}], None, "US"
    if not regiao:
        for l in locais:
            nome = l["nome"].split(",")[0].strip()
            if l["tipo"] == 2 and re.search(rf"(?<!\w){re.escape(simples(nome))}(?!\w)", s):
                regiao = ("US", UF_EUA.get(nome, nome))
    if regiao:
        return [], regiao, regiao[0]
    if citado:
        return [], None, citado
    # uma menção solta não faz de um texto em espanhol uma notícia da Suécia
    fala = HISPANICOS if lingua == "spa" else {"BR", "PT", "AO", "MZ"} if lingua == "por" else None
    ordem = [p for p in ordem if not fala or p in fala or conta[p] >= 4]
    return [], None, ordem[0] if ordem else None


def interpretar_linha(c):
    """Uma linha do GKG vira uma notícia, ou None."""
    m = re.search(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", c[-1])
    if len(c) < 20 or not m or not c[4].startswith(("http://", "https://")):
        return None
    lingua = (re.search(r"srclc:(\w{3})", c[25] if len(c) > 25 else "") or [0, "eng"])[1]
    titulo = limpar_titulo(m.group(1))
    tipo = classificar(titulo, lingua)
    if not tipo:
        return None
    visto = datetime.strptime(c[1][:14], "%Y%m%d%H%M%S").replace(tzinfo=UTC)
    p = re.search(r"<PAGE_PRECISEPUBTIMESTAMP>(\d{14})", c[-1])
    if p:
        try:
            pub = datetime.strptime(p.group(1), "%Y%m%d%H%M%S").replace(tzinfo=UTC)
            if visto - pub > timedelta(days=3):      # matéria velha que voltou à capa
                return None
            visto = min(visto, pub)
        except ValueError:
            pass
    veiculo = re.sub(r"^www\.", "", c[3])
    n = {"id": hashlib.sha1(c[4].encode()).hexdigest()[:12], "quando": visto.isoformat(timespec="minutes"), "titulo": titulo, "url": c[4], "veiculo": veiculo, "lingua": lingua, "tipo": tipo, "mm": pedra_mm(titulo)}
    cidades, regiao, n["pais"] = escolher_lugar(titulo, lugares(c[10]), veiculo, lingua)
    if lingua == "por" and n["pais"] in (None, "BR"):
        cidades = [{"lugar": m1["nome"], "uf": m1["uf"], "lat": m1["lat"], "lon": m1["lon"], "ibge": m1["ibge"], "pais": "BR"} for m1 in achar_cidades(titulo, None, titulo)[:3]]
        n["pais"] = "BR"
    if regiao and not cidades:
        n["uf"] = regiao[1]
    n["lugares"] = [{k: x[k] for k in ("lugar", "uf", "lat", "lon", "ibge", "aprox") if x.get(k)} for x in cidades]
    return {k: v for k, v in n.items() if v not in (None, "", [])}


def ler_arquivo(nome):
    z = zipfile.ZipFile(io.BytesIO(baixar(BASE + nome, tentativas=2, limite=120, binario=True)))
    saida = []
    for bruto in z.open(z.namelist()[0]):
        i = bruto.find(b"<PAGE_TITLE>")
        if i < 0 or not RAPIDO.search(html.unescape(bruto[i:bruto.find(b"</PAGE_TITLE>", i)].decode("utf-8", "replace"))):
            continue
        n = interpretar_linha(bruto.decode("utf-8", "replace").rstrip("\n").split("\t"))
        if n:
            saida.append(n)
    return saida


def coletar(inicio, fim, fios=8):
    """Lê os arquivos de 15 em 15 minutos entre as duas horas. Devolve (notícias, até quando leu, quantos arquivos falharam)."""
    t = inicio.astimezone(UTC).replace(second=0, microsecond=0)
    t -= timedelta(minutes=t.minute % 15)
    nomes = []
    while t < fim:
        t += timedelta(minutes=15)
        nomes += [(t, f"{t:%Y%m%d%H%M%S}.gkg.csv.zip"), (t, f"{t:%Y%m%d%H%M%S}.translation.gkg.csv.zip")]
    def um(x):
        try:
            return x[0], ler_arquivo(x[1])
        except Exception:
            return x[0], None
    achados, falhas, lido = {}, 0, inicio
    with ThreadPoolExecutor(fios) as ex:
        for quando, lista in ex.map(um, nomes):
            if lista is None:
                falhas += 1
                continue
            lido = max(lido, quando)
            for n in lista:
                achados.setdefault(n["id"], n)
    if nomes and falhas == len(nomes):
        raise RuntimeError("nenhum arquivo do GDELT respondeu")
    # A mesma matéria republicada no mesmo site conta uma vez.
    unicos = {}
    for n in achados.values():
        unicos.setdefault((n["veiculo"], simples(n["titulo"])[:80]), n)
    return sorted(unicos.values(), key=lambda n: n["quando"]), lido, falhas
