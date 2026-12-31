"""Les ordres du murmure en anglais, espagnol et arabe. Le français est dans djet-ecoute."""
import difflib, re, time, unicodedata, urllib.parse
VOL = "@DEFAULT_AUDIO_SINK@"
def plat(t):
    t = unicodedata.normalize("NFKD", t.lower()); t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub("[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه").replace("ـ", "")   # l'arabe s'écrit de plusieurs façons
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9%+\u0621-\u064a ]", " ", t.replace("'", ""))).strip()
def _n(mots, val): return dict(zip(mots.split(), val))
NOMBRES = {
 "en": _n("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred half", [*range(21), 30, 40, 50, 60, 70, 80, 90, 100, 50]),
 "es": _n("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince veinte veinticinco treinta cuarenta cincuenta sesenta setenta ochenta noventa cien mitad", [*range(16), 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 50]),
 "ar": _n("صفر واحد اثنين ثلاثه اربعه خمسه سته سبعه ثمانيه تسعه عشره عشر عشرين عشرون ثلاثين ثلاثون اربعين اربعون خمسين خمسون ستين ستون سبعين سبعون ثمانين ثمانون تسعين تسعون مئه مائه ميه نصف", [*range(11), 10, 20, 20, 30, 30, 40, 40, 50, 50, 60, 60, 70, 70, 80, 80, 90, 90, 100, 100, 100, 50])}
LIENS = {"en": {"a", "and"}, "es": {"y"}, "ar": {"و"}}
def nombre(t, c):
    m = re.search(r"\b\d+\b", t)
    if m: return int(m[0])
    v, vu = 0, False
    for x in t.split():
        if c == "ar" and x not in NOMBRES[c] and x[:1] in "وب" and x[1:] in NOMBRES[c]: x = x[1:]   # « et vingt », « à vingt » en un seul mot
        if x in NOMBRES[c]: k = NOMBRES[c][x]; v = 100 if k == 100 and v < 2 else v + k; vu = True
        elif vu and x not in LIENS[c]: break
    return v if vu else None
# (action, motif, refus éventuel). L'ordre compte : la première ligne qui convient l'emporte.
MOTIFS = {
"en": [
 ("annuler", r"^(cancel|never mind|nevermind|forget it|stop)$"),
 ("appeler", r"^(?:call|phone|ring|video call)\b(?! the police| an ambulance)(?: (?:my )?(?P<q>.+))?$|\bvideo call\b"),
 ("traduire", r"\btranslate\b"),
 ("greffier", r"\b(?:sign|fill in|fill out|merge|combine)\b.*\b(?:pdf|documents?|forms?|papers?|contracts?|lease|pages?)\b"), ("envol", r"\bwayland\b|\b(?:new|old) display\b|\btake ?off\b"), ("bazar", r"\bbaza+r\b|\b(?:more|new|find)\b.*\blandscapes?\b"), ("tenir", r"\b(?:last|hold|make it)\b.*\b(?:until|till|another)\b.*"), ("economie-non", r"\bstop saving\b|\bnormal mode\b"), ("economie", r"\bsave\b.*\b(?:battery|power|energy)\b|\b(?:battery|power) sav(?:er|ing)\b"), ("batterie", r"\b(?:how much|how long|level|left)\b.*\bbattery\b|\bbattery\b.*\b(?:left|last|level)\b|\bpower\b.*\buse\b"), ("turbo", r"\bgames?\b.*\b(?:lag|lags|lagging|slow|stutters?|smoother|faster)\b|\b(?:tune|optimi[sz]e|speed up)\b.*\bgames?\b"), ("fenetres", r"\b(?:arrange|tidy|tile|organi[sz]e)\b.*\bwindows?\b|\bwindows?\b.*\bside by side\b"), ("activites", r"\b(?:show|see)\b.*\b(?:activities|desktops|all windows)\b"), ("affiche", r"\b(?:make|create|design|prepare)\b.*\b(?:poster|flyer|invitation)\b"), ("retouche", r"\b(?:edit|retouch|enhance|crop)\b.*\b(?:photo|picture|image)\b|\bremove\b.*\bbackground\b"), ("cv", r"\b(?:make|write|create|prepare|start)\b.*\b(?:cv|resume)\b"), ("lettre", r"\b(?:write|make|prepare|start)\b.*\bletter\b"),
 ("clef", r"\b(?:open|show|find|get|what is|what s|where are|look up)\b.*\bpasswords?\b|^(?:my )?passwords$", r"wi ?fi|router|session|forgot|change"),
 ("loupe", r"\b(?:where (?:is|are)|find|look for|search for|search)(?: me)? (?:my |the |a )?(?P<q>(?:[a-z]+ ){0,3}(?:files?|documents?|invoices?|bills?|contracts?|letters?|resume|cv|pdfs?|spreadsheets?|folders?|papers?)\b.*)", r"internet|\bweb\b"),
 ("eteindre", r"\b(shut ?down|turn off|power off|switch off)\b.*\b(computer|pc|machine|laptop)\b|\b(shut ?down)$"), ("redemarrer", r"\b(restart|reboot)\b"),
 ("veille", r"\b(sleep|suspend|stand ?by)\b", r"wake|not|wont"), ("verrouiller", r"\block\b.*\b(screen|session|computer|pc)\b|^lock$"),
 ("son", r"\bunmute\b|\b(sound|volume) back\b|\bturn (the )?(sound|volume) on\b"), ("muet", r"\bmute\b|\b(cut|turn off|switch off)\b.*\b(sound|volume|audio)\b|\bsilence\b"),
 ("volume", r"\b(volume|sound)\b.*\b(to|at)\b"), ("volume+", r"\b(volume|sound)\b.*\b(up|louder|higher)\b|\b(raise|increase|turn up)\b.*\b(volume|sound)\b|^louder$"), ("volume-", r"\b(volume|sound)\b.*\b(down|lower|quieter)\b|\b(lower|decrease|reduce|turn down)\b.*\b(volume|sound)\b|^quieter$"),
 ("luminosite+", r"\b(brighter|(raise|increase|turn up)\b.*\bbrightness|brightness up)\b"), ("luminosite-", r"\b(dimmer|(lower|decrease|reduce|turn down)\b.*\bbrightness|brightness down)\b"),
 ("heure", r"\bwhat time\b|\bwhats the time\b|\bthe time is it\b", r"wrong"), ("date", r"\bwhat day\b|\bwhats the date\b|\bwhat is the date\b|\bwhats today\b"),
 ("rendezvous", r"\b(add|schedule|create|book)\b.*\b(appointment|meeting|event|calendar)\b"), ("jouer", r"\bplay (?!music\b|the music\b|some music\b|a song\b)(?P<q>.+)"), ("filmer", r"\b(?:record|film)\b.*\bscreen\b"), ("filmer-stop", r"\bstop\b.*\b(?:recording|filming)\b"), ("meteo", r"\bweather\b|\bneed an umbrella\b|\bwill it rain\b"), ("journee", r"^good (?:morning|evening)\b|\bprepare my day\b|\bhow does my day look\b"), ("apayer", r"\b(what do i (?:have to|need to|owe)|bills?)\b.*\b(pay|due|owe)\b|\bbills due\b"), ("budget", r"\bhow much\b.*\b(spend|spent)\b|\bmy budget\b", r"\bopen\b"), ("programme", r"\b(whats on|what do i have|my (schedule|agenda|calendar|appointments))\b", r"\bopen\b"),
 ("dictee", r"\b(take|start) dictation\b|\bdictation\b|\bwrite what i say\b"), ("copiste", r"\bread the text\b|\bread this (image|picture)\b"),
 ("capture", r"\bscreen ?shot\b|\bcapture\b.*\bscreen\b"), ("jeu-off", r"\b(stop|disable|turn off|leave)\b.*\bgam(e|ing) mode\b|\bgam(e|ing) mode off\b"), ("jeu-on", r"\bgam(e|ing) mode\b"),
 ("theme-clair", r"\b(light|bright)\b.*\b(theme|mode)\b"), ("theme-sombre", r"\bdark\b.*\b(theme|mode)\b"), ("sauvegarde", r"\bback ?up\b"),
 ("sante", r"\b(health|state|status)\b.*\b(computer|pc|disk|battery|laptop)\b"), ("maj", r"\bupdate\b", r"fail|error"),
 ("chercher", r"\b(?:search(?: for)?|look up|google|find me)(?: on the (?:internet|web)| the web for| the internet for)? (?P<q>.+)"),
 ("ouvrir", r"\b(?:open|launch|start|run|show me|show)(?: up)? (?P<q>.+)")],
"es": [
 ("annuler", r"^(cancela|cancelar|olvidalo|dejalo|para|nada)$"),
 ("appeler", r"^(?:llama|llamar|telefonea)\b(?: a)?(?: (?:mi )?(?P<q>.+))?$|\bvideollamada\b"),
 ("traduire", r"\b(?:traduce|traducir|traduceme)\b"),
 ("greffier", r"\b(?:firma|firmar|rellena|rellenar|une|unir|junta|juntar)\b.*\b(?:pdf|documentos?|formularios?|papeles?|contratos?|paginas?)\b"), ("envol", r"\bwayland\b|\bnueva pantalla\b|\bdespegue\b"), ("bazar", r"\bbazar\b|\b(?:mas|nuevos|busca)\b.*\bpaisajes?\b"), ("tenir", r"\b(?:aguanta|aguante|dure|durar|aguantar)\b.*\bhasta\b"), ("economie-non", r"\bdeja de ahorrar\b|\bmodo normal\b"), ("economie", r"\bahorra(?:r)?\b.*\b(?:bateria|energia|luz)\b|\bmodo ahorro\b"), ("batterie", r"\b(?:cuanta|cuanto|queda|nivel)\b.*\bbateria\b|\bbateria\b.*\b(?:queda|dura|nivel)\b|\bcuanto consume\b"), ("turbo", r"\bjuegos?\b.*\b(?:lentos?|fluidos?|tirones|lag)\b|\b(?:ajusta|optimiza|acelera)\b.*\bjuegos?\b"), ("fenetres", r"\b(?:ordena|ordenar|organiza|coloca)\b.*\bventanas?\b"), ("activites", r"\b(?:muestra|ver|ensena)\b.*\b(?:actividades|escritorios|todas las ventanas)\b"), ("affiche", r"\b(?:haz|hacer|crea|crear|prepara)\b.*\b(?:cartel|invitacion|folleto)\b"), ("retouche", r"\b(?:retoca|retocar|mejora|recorta|edita)\b.*\b(?:foto|imagen)\b|\bquita\w*\b.*\bfondo\b"), ("cv", r"\b(?:haz|hacer|escribe|crea|crear|prepara)\b.*\b(?:cv|curriculum)\b"), ("lettre", r"\b(?:haz|hacer|escribe|escribir|prepara)\b.*\bcarta\b"),
 ("clef", r"\b(?:abre|muestra|busca|dame|cual es|ver)\b.*\bcontrasenas?\b|^(?:mis )?contrasenas$", r"wi ?fi|router|sesion|olvid|cambi"),
 ("loupe", r"\b(?:donde esta|donde estan|busca|buscar|encuentra)(?:me)? (?:mi |mis |el |la |los |las |un |una )?(?P<q>(?:archivos?|documentos?|facturas?|contratos?|cartas?|curriculum|cv|pdfs?|hojas?|carpetas?|papeles?)\b.*)", r"internet|\bweb\b"),
 ("eteindre", r"\bapaga(r)?\b.*\b(ordenador|computadora|computador|pc|equipo|portatil)\b"), ("redemarrer", r"\b(reinicia|reiniciar)\b"),
 ("veille", r"\b(suspende|suspender|suspension|reposo|duerme)\b", r"\bno\b"), ("verrouiller", r"\bbloquea(r)?\b.*\b(pantalla|sesion|ordenador|pc|equipo)\b"),
 ("son", r"\b(activa|vuelve a poner|pon|devuelve)\b.*\bsonido\b(?! (a|al)\b)"), ("muet", r"\b(silencia|silencio|quita|corta|apaga)\b.*\b(sonido|volumen|audio)\b|^silencio$|^silencia$"),
 ("volume", r"\b(volumen|sonido)\b.*\b(a|al)\b"), ("volume+", r"\b(sube|subir|aumenta)\b.*\b(volumen|sonido)\b|^mas (alto|fuerte)$"), ("volume-", r"\b(baja|bajar|reduce)\b.*\b(volumen|sonido)\b|^mas bajo$"),
 ("luminosite+", r"\b(sube|aumenta|mas)\b.*\b(brillo|luminosidad)\b"), ("luminosite-", r"\b(baja|reduce|menos)\b.*\b(brillo|luminosidad)\b"),
 ("heure", r"\bque hora\b", r"mal|incorrect"), ("date", r"\bque dia\b|\bque fecha\b|\bfecha de hoy\b"),
 ("rendezvous", r"\b(anade|crea|apunta|pon)\b.*\b(cita|reunion|evento|agenda)\b"), ("jouer", r"\bjugar (?:a|al|con) (?P<q>.+)"), ("filmer", r"\bgraba\b.*\bpantalla\b"), ("filmer-stop", r"\b(?:para|deja) de grabar\b"), ("meteo", r"\bque tiempo\b|\bel tiempo\b|\bva a llover\b|\bparaguas\b"), ("journee", r"^buen(?:os|as) (?:dias|tardes|noches)\b|\bprepara(?:me)? (?:el|mi) dia\b"), ("apayer", r"\b(que|cuanto|cuales)\b.*\bpagar\b|\bfacturas pendientes\b"), ("budget", r"\bcuanto\b.*\bgastado\b|\bmi presupuesto\b", r"\babre\b"), ("programme", r"\b(que tengo|mi agenda|mis citas)\b", r"\babre\b"),
 ("dictee", r"\bdictado\b|\bescribe lo que digo\b"), ("copiste", r"\blee el texto\b"),
 ("capture", r"\bcaptura\b.*\bpantalla\b"), ("jeu-off", r"\b(desactiva|quita|apaga|sal del?)\b.*\bmodo juego\b"), ("jeu-on", r"\bmodo juego\b"),
 ("theme-clair", r"\b(tema|modo)\b.*\bclaro\b"), ("theme-sombre", r"\b(tema|modo)\b.*\boscuro\b"), ("sauvegarde", r"\bcopia de seguridad\b|\bguarda mis archivos\b|\brespalda\b"),
 ("sante", r"\b(estado|salud)\b.*\b(ordenador|pc|equipo|disco|bateria|computadora)\b"), ("maj", r"\b(actualiza|actualizar)\b", r"fallo|error"),
 ("chercher", r"\b(?:busca|buscar|buscame|encuentra)(?: en (?:internet|la web|google))? (?P<q>.+)"),
 ("ouvrir", r"\b(?:abre|abrir|abreme|lanza|inicia|ejecuta|muestra|muestrame)(?:me)? (?P<q>.+)")],
"ar": [
 ("annuler", r"^(الغاء|الغ|انس الامر|توقف|لا شيء)$"),
 ("appeler", r"^(?:اتصل|كلم|هاتف)(?: ب ?| )?(?P<q>.*)$|مكالمه فيديو"),
 ("traduire", r"(?:ترجم|ترجمة|ترجمه)"),
 ("greffier", r"(?:وقع|املا|ادمج).*(?:بي دي اف|مستند|استماره|استمارة|ورقه|ورقة|عقد|وثيقه|وثيقة)"), ("envol", r"العرض الجديد|الاقلاع"), ("bazar", r"البازار|بازار"), ("tenir", r"(?:اصمد|حافظ).*(?:حتي|حتى)"), ("economie", r"(?:وفر|توفير).*(?:البطاريه|البطارية|الطاقه|الطاقة)"), ("batterie", r"(?:كم|مستوي|مستوى).*(?:البطاريه|البطارية)"), ("turbo", r"(?:سرع|حسن|اضبط).*(?:اللعبه|اللعبة|الالعاب|العابي)|(?:اللعبه|اللعبة).*(?:بطيئه|بطيئة|تتقطع)"), ("fenetres", r"(?:رتب|نظم).*(?:النوافذ|نوافذ)"), ("activites", r"(?:اعرض|اظهر).*(?:الانشطه|الانشطة|انشطتي|كل النوافذ)"), ("affiche", r"(?:اصنع|انشئ|جهز|اعد).*(?:ملصق|دعوه|دعوة|اعلان)"), ("retouche", r"(?:عدل|حسن).*(?:صوره|صورة|الصوره|الصورة)|ازل.*الخلفي"), ("cv", r"(?:اكتب|اعد|انشئ|جهز).*(?:سيره|سيرة|السيره|السيرة)"), ("lettre", r"(?:اكتب|اعد|جهز).*(?:رساله|رسالة)", r"بريد"),
 ("clef", r"(?:افتح|اعرض|اظهر|ما هي|جد|ابحث عن).*(?:كلمات|كلمه|كلمة) (?:المرور|السر|مرور|سر)|^كلمات (?:المرور|السر)", r"واي ?فاي|الجلسه|الجلسة|نسيت|غير"),
 ("loupe", r"(?:اين|ابحث عن|جد) (?P<q>(?:ال)?(?:ملف|مستند|فاتوره|فاتورة|عقد|رساله|رسالة|مجلد|وثيقه|وثيقة)\S*.*)", r"الانترنت"),
 ("eteindre", r"\b(اطفي|اطفيء|اطفا|اطفاء|اغلق|اقفل)\b.*\b(الحاسوب|الكمبيوتر|الجهاز|الحاسب)\b"), ("redemarrer", r"\b(اعد|اعاده)\b.*\b(تشغيل|التشغيل)\b"),
 ("veille", r"\b(وضع السكون|وضع النوم|نم|السكون)\b"), ("verrouiller", r"\b(اقفل|قفل|اغلق)\b.*\b(الشاشه|الجلسه)\b"),
 ("son", r"\b(اعد|ارجع|شغل)\b.*\bالصوت\b"), ("muet", r"\b(اكتم|كتم|اسكت|اقطع|اطفي)\b.*\bالصوت\b|^(صمت|اكتم)$"),
 ("volume+", r"\b(ارفع|زد|زود|علي)\b.*\bالصوت\b(?!.* (الي|علي)\b)"), ("volume-", r"\b(اخفض|خفض|قلل|انقص|وطي)\b.*\bالصوت\b(?!.* (الي|علي)\b)"), ("volume", r"\bالصوت\b.*\b(الي|علي)\b"),
 ("luminosite+", r"\b(ارفع|زد|زود)\b.*\b(السطوع|الاضاءه)\b"), ("luminosite-", r"\b(اخفض|خفض|قلل)\b.*\b(السطوع|الاضاءه)\b"),
 ("heure", r"\bكم الساعه\b|\bالساعه كم\b|\bما الساعه\b"), ("date", r"\b(اي يوم|ما اليوم|ما تاريخ|تاريخ اليوم|ما هو اليوم)\b"),
 ("jouer", r"\bالعب (?P<q>.+)"),
 ("filmer", r"(?:صور|سجل) الشاشه"), ("filmer-stop", r"اوقف (?:التصوير|التسجيل)"),
 ("meteo", r"الطقس|حاله الجو|هل ستمطر"), ("journee", r"^صباح الخير|^مساء الخير|جهز (?:لي )?يومي"),
 ("apayer", r"فواتير|يجب ان ادفع"), ("budget", r"كم (?:انفقت|صرفت)|ميزانيتي"),
 ("programme", r"\b(ماذا لدي|مواعيدي|جدولي)\b"),
 ("dictee", r"\b(املاء|الاملاء|اكتب ما اقول)\b"), ("copiste", r"\bاقرا النص\b"),
 ("capture", r"\b(صوره|لقطه|التقط|صور)\b.*\b(الشاشه|للشاشه|شاشه)\b"), ("jeu-off", r"\b(اوقف|عطل|اطفي)\b.*\bوضع (اللعب|الالعاب)\b"), ("jeu-on", r"\bوضع (اللعب|الالعاب)\b"),
 ("theme-clair", r"\b(المظهر|الوضع|مظهر|وضع)\b.*\b(الفاتح|فاتح)\b"), ("theme-sombre", r"\b(المظهر|الوضع|مظهر|وضع)\b.*\b(الداكن|داكن|المظلم)\b"), ("sauvegarde", r"\b(نسخه احتياطيه|انسخ ملفاتي|احفظ ملفاتي)\b"),
 ("sante", r"\b(حاله|صحه)\b.*\b(الحاسوب|الكمبيوتر|الجهاز|القرص|البطاريه)\b"), ("maj", r"\b(حدث|تحديث)\b", r"فشل|خطا"),
 ("chercher", r"\b(?:ابحث|يبحث|بحث|دور)(?: لي)?(?: علي (?:الانترنت|الويب))?(?: عن)? (?P<q>.+)"),
 ("ouvrir", r"\b(?:افتح|شغل|اعرض|ارني)(?: لي)? (?P<q>.+)")]}
REP = {
"en": dict(rien="I heard nothing.", annuler="All right.", eteindre="Turn off the computer?", redemarrer="Restart the computer?", veille="Good night.", verrouiller="Session locked.", muet="Sound off.", son="The sound is back.", volume="Volume at {n} percent.", plus="Louder.", moins="Quieter.", lum="There you go.", capture="Screenshot saved in your pictures.", jeu1="Gaming mode on.", jeu0="Gaming mode off.", clair="Light theme.", sombre="Dark theme.", jouer="Have fun.", filmer="Recording.", filmerstop="It's a wrap.", meteo="Let me check the sky.", journee="Hello!", apayer="Let me look.", budget="Let me add it up.", rendezvous="I am writing it down.", programme="Let me see.", dictee="I am listening, speak.", copiste="Give me the image to read.", sauvegarde="Opening the backup.", sante="Here is the state of your computer.", maj="Checking for news.", chercher="Searching for {q}.", ouvrir="Opening {q}.", inconnu="I cannot find {q}.", cerveau="Let me think.", aide="Let me see how to help."),
"es": dict(rien="No he oído nada.", annuler="De acuerdo.", eteindre="¿Apagar el ordenador?", redemarrer="¿Reiniciar el ordenador?", veille="Buenas noches.", verrouiller="Sesión bloqueada.", muet="Sonido apagado.", son="El sonido ha vuelto.", volume="Volumen al {n} por ciento.", plus="Más alto.", moins="Más bajo.", lum="Ya está.", capture="Captura guardada en tus imágenes.", jeu1="Modo juego activado.", jeu0="Modo juego desactivado.", clair="Tema claro.", sombre="Tema oscuro.", jouer="Buena partida.", filmer="Grabando.", filmerstop="Ya está grabado.", meteo="Miro el cielo.", journee="¡Hola!", apayer="Déjame ver.", budget="Hago las cuentas.", rendezvous="Lo apunto.", programme="Vamos a ver.", dictee="Te escucho, habla.", copiste="Dame la imagen.", sauvegarde="Abro la copia de seguridad.", sante="Este es el estado de tu ordenador.", maj="Miro si hay novedades.", chercher="Busco {q}.", ouvrir="Abro {q}.", inconnu="No encuentro {q}.", cerveau="Déjame pensar.", aide="Miro cómo ayudarte."),
"ar": dict(rien="لم أسمع شيئًا.", annuler="حسنًا.", eteindre="هل أطفئ الحاسوب؟", redemarrer="هل أعيد تشغيل الحاسوب؟", veille="ليلة سعيدة.", verrouiller="تم قفل الجلسة.", muet="تم كتم الصوت.", son="عاد الصوت.", volume="الصوت على {n} بالمئة.", plus="صوت أعلى.", moins="صوت أخفض.", lum="تم.", capture="حُفظت لقطة الشاشة في صورك.", jeu1="وضع اللعب مفعّل.", jeu0="وضع اللعب متوقف.", clair="المظهر الفاتح.", sombre="المظهر الداكن.", jouer="لعبًا ممتعًا.", filmer="أصور الآن.", filmerstop="تم التصوير.", meteo="أنظر إلى السماء.", journee="أهلًا!", apayer="دعني أرى.", budget="أحسب الآن.", rendezvous="أدوّنه.", programme="لنرَ.", dictee="أنا أستمع، تكلم.", copiste="أعطني الصورة.", sauvegarde="أفتح النسخ الاحتياطي.", sante="هذه حالة حاسوبك.", maj="أتحقق من الجديد.", chercher="أبحث عن {q}.", ouvrir="أفتح {q}.", inconnu="لا أجد {q}.", cerveau="دعني أفكر.", aide="أرى كيف أساعدك.")}
SYN = {
"en": {"internet": "navigateur", "the internet": "navigateur", "browser": "navigateur", "web browser": "navigateur", "web": "navigateur", "files": "fichiers", "folders": "fichiers", "documents": "documents", "pictures": "mes images", "photos": "mes photos", "music": "ma musique", "downloads": "telechargements", "settings": "parametres", "terminal": "terminal", "store": "boutique", "shop": "boutique", "app store": "boutique", "word processor": "word", "word": "word", "spreadsheet": "excel", "excel": "excel", "calculator": "calculatrice", "powerpoint": "powerpoint"},
"es": {"internet": "navigateur", "navegador": "navigateur", "web": "navigateur", "archivos": "fichiers", "carpetas": "fichiers", "documentos": "documents", "imagenes": "mes images", "fotos": "mes photos", "musica": "ma musique", "descargas": "telechargements", "ajustes": "parametres", "configuracion": "parametres", "terminal": "terminal", "tienda": "boutique", "procesador de textos": "word", "word": "word", "hoja de calculo": "excel", "excel": "excel", "calculadora": "calculatrice", "powerpoint": "powerpoint"},
"ar": {"الانترنت": "navigateur", "المتصفح": "navigateur", "الويب": "navigateur", "ملفاتي": "fichiers", "الملفات": "fichiers", "مستنداتي": "documents", "المستندات": "documents", "صوري": "mes images", "الصور": "mes images", "موسيقاي": "ma musique", "الموسيقي": "ma musique", "التنزيلات": "telechargements", "الاعدادات": "parametres", "الطرفيه": "terminal", "المتجر": "boutique", "الحاسبه": "calculatrice", "الاله الحاسبه": "calculatrice"}}
ARTICLES = {"en": r"^(?:the |a |an |my |app |application |program |up )+", "es": r"^(?:el |la |los |las |un |una |mi |mis |aplicacion |programa )+", "ar": r"^(?:برنامج |تطبيق )+"}
DEBUT = {"en": r"^(?:please |hey |ok |okay |can you |could you |would you |i want to |i want you to |djet ?os )+", "es": r"^(?:por favor |oye |ok |puedes |podrias |quiero |djet ?os )+", "ar": r"^(?:من فضلك |لو سمحت |هل يمكنك ان |هل يمكنك |اريد ان |يا )+"}
PANNE = {"en": r"\b(work|works|working|broken|slow|frozen|stuck|crash\w*|wifi|wi fi|bluetooth|print\w*|sound|screen|keyboard|battery|disk|no more)\b", "es": r"\b(funciona\w*|roto|lento|bloquead\w*|wifi|bluetooth|impr\w*|sonido|pantalla|teclado|bateria|disco|tengo)\b", "ar": r"(لا يعمل|لا تعمل|بطيء|معلق|واي فاي|بلوتوث|طابع|الصوت|الشاشه|لوحه المفاتيح|البطاريه|القرص|ليس لدي)"}
ORDRES = {
"en": ["turn up the volume", "turn down the volume", "louder", "quieter", "mute", "unmute", "turn off the computer", "restart the computer", "put the computer to sleep", "lock the screen", "what time is it", "what day is it", "take a screenshot", "gaming mode", "stop gaming mode", "light theme", "dark theme", "back up my files", "update the computer", "never mind", "cancel", "raise the brightness", "lower the brightness",
       *(f"open {x}" for x in ("the internet", "the browser", "my files", "my documents", "my pictures", "my music", "my downloads", "the settings", "the store", "the terminal", "the calculator")), *(f"set the volume to {x} percent" for x in ("ten", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "one hundred")), "i have no sound", "i have no internet", "the bluetooth does not work", "my computer is slow", "the printer does not work"],
"es": ["sube el volumen", "baja el volumen", "más alto", "más bajo", "silencia el sonido", "activa el sonido", "apaga el ordenador", "reinicia el ordenador", "suspende el ordenador", "bloquea la pantalla", "qué hora es", "qué día es hoy", "haz una captura de pantalla", "activa el modo juego", "desactiva el modo juego", "pon el tema claro", "pon el tema oscuro", "haz una copia de seguridad", "actualiza el ordenador", "olvídalo", "cancela", "sube el brillo", "baja el brillo",
       *(f"abre {x}" for x in ("internet", "el navegador", "mis archivos", "mis documentos", "mis imágenes", "mis fotos", "mi música", "mis descargas", "los ajustes", "la tienda", "el terminal", "la calculadora")), *(f"pon el volumen al {x} por ciento" for x in ("diez", "veinte", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa", "cien")), "no tengo sonido", "no tengo internet", "el bluetooth no funciona", "mi ordenador está lento", "la impresora no funciona"],
"ar": []}   # le modèle arabe a un dictionnaire figé : pas de seconde écoute guidée, mais un rapprochement avec ces ordres
PROCHES = ["ارفع الصوت", "اخفض الصوت", "اكتم الصوت", "أعد الصوت", "أطفئ الحاسوب", "أعد تشغيل الحاسوب", "اقفل الشاشة", "كم الساعة", "ما اليوم", "التقط صورة للشاشة", "شغل وضع اللعب", "أوقف وضع اللعب", "المظهر الداكن", "المظهر الفاتح", "ارفع السطوع", "اخفض السطوع", "إلغاء",
  "افتح المتصفح", "افتح الإنترنت", "افتح ملفاتي", "افتح مستنداتي", "افتح صوري", "افتح الموسيقى", "افتح التنزيلات", "افتح الإعدادات", "افتح المتجر", "افتح الحاسبة", "الطابعة لا تعمل", "ليس لدي صوت", "ليس لدي إنترنت"]
def proche(t):
    """l'ordre connu le plus ressemblant, s'il l'est nettement plus que les autres"""
    p = plat(t).replace(" ", "")
    if not p or len(plat(t).split()) > 5: return t
    n = sorted(((difflib.SequenceMatcher(None, p, plat(o).replace(" ", "")).ratio(), o) for o in PROCHES), reverse=True)
    return n[0][1] if n[0][0] >= .72 and n[0][0] - n[1][0] >= .04 else t
VIDES = {"en": {"the", "a", "my", "to", "of"}, "es": {"el", "la", "los", "las", "mi", "mis", "de", "un", "una"}, "ar": set()}
def fabrique(c, lance, applis, cerveau):
    R = REP[c]
    def comprendre(t, liste=None):
        p = re.sub(DEBUT[c], "", plat(t)); A = lambda nom, cmd, rep, sur=False: (nom, cmd, rep, sur)
        question = A("cerveau", ["djet-cerveau", "--dire", "--question", t], R["cerveau"]) if cerveau else A("aide", ["djet-aide", "--dire", t], R["aide"])
        if not p: return A("rien", None, R["rien"])
        import djet_foyer; v = djet_foyer.voix(t, c, nombre(p, c))
        if v: return A(*v)
        if c == "ar" and not any(re.search(x[1], p) for x in MOTIFS[c]):
            u = proche(t)
            if u != t: return comprendre(u, liste)
        if len(p.split()) > 14 and not any(x[0] == "traduire" and re.search(x[1], p) for x in MOTIFS[c]): return question   # une longue phrase n'est pas un ordre
        for nom, motif, *refus in MOTIFS[c]:
            m = re.search(motif, p)
            if not m or refus and re.search(refus[0], p): continue
            if nom == "volume":
                n = nombre(p, c)
                if n is None: continue
                n = min(n, 100); return A(nom, ["sh", "-c", f"wpctl set-mute {VOL} 0; wpctl set-volume {VOL} {n}%"], R[nom].format(n=n))
            if nom == "traduire":
                from djet_traduit import langue_dite, mot_pour_mot; m = re.search({"en": r"translate\s*(.*?)(?:\s+(?:in|into|to)\s+(\w+))?\s*$", "es": r"traduc\w*\s*(.*?)(?:\s+al?\s+(\w+))?\s*$", "ar": r"ترجم\w*\s*(.*?)(?:\s+(?:الى|إلى)\s+(?:اللغة |اللغه )?(\w+))?\s*$"}[c], p); v = langue_dite(m[2] or "", c) if m else None; q = m[1].strip() if m else ""; q = "" if re.fullmatch(r"(?:me |esto|this|that|it|the (?:text|page|screen)|la pantalla|el texto|هذا|هذه|الشاشه|الشاشة|النص)?", q) else q
                return A(nom, ["djet-interprete", *(["--texte", mot_pour_mot(t, q), "--dire"] if q else ["--ici"]), *(["--vers", v] if v else [])], {"en": "Here you go.", "es": "Aquí tienes.", "ar": "تفضل."}[c])
            if nom == "appeler": from djet_salon import trouve; q = (m["q"] or "").strip(); v = trouve(q) or c == "ar" and trouve(re.sub(r"^ب", "", q)); return A(nom, ["djet-salon", *(["--appelle", v["nom"]] if v else [])], ({"en": "Calling {n}.", "es": "Llamo a {n}.", "ar": "أتصل بـ {n}."} if v else {"en": "Opening The Living Room.", "es": "Abro El Salón.", "ar": "أفتح الصالون."})[c].format(n=v and v["nom"]))
            if nom == "envol": return A(nom, ["djet-envol"], {"en": "Opening Takeoff.", "es": "Abro el despegue.", "ar": "أفتح الإقلاع."}[c])
            if nom == "bazar": return A(nom, ["djet-bazar"], {"en": "Opening The Bazaar.", "es": "Abro el bazar.", "ar": "أفتح البازار."}[c])
            if nom == "tenir": return A(nom, ["djet-econome", "--tenir-dit", t], {"en": "I'll see to it.", "es": "Me encargo.", "ar": "سأتولى الأمر."}[c])
            if nom in ("economie", "economie-non"): return A(nom, ["djet-econome", "--mode", "economie" if nom == "economie" else "auto"], ({"en": "Saving power.", "es": "Ahorrando.", "ar": "أوفر الطاقة."} if nom == "economie" else {"en": "Back to normal.", "es": "Como antes.", "ar": "كما كان."})[c])
            if nom == "batterie": return A(nom, ["djet-econome", "--dire"], {"en": "Let me check.", "es": "Voy a ver.", "ar": "سأتحقق."}[c])
            if nom == "turbo": return A(nom, ["djet-turbo"], {"en": "Let's see what slows it down.", "es": "Veamos qué lo frena.", "ar": "لنرَ ما الذي يبطئها."}[c])
            if nom in ("fenetres", "activites"): return A(nom, ["djet-orchestre", "--range" if nom == "fenetres" else "--vue"], {"en": "There you go.", "es": "Ya está.", "ar": "تم."}[c])
            if nom in ("affiche", "retouche"): return A(nom, ["djet-pinceau"], {"en": "Here we go.", "es": "Vamos allá.", "ar": "هيا بنا."}[c])
            if nom in ("greffier", "cv", "lettre"): return A(nom, ["djet-greffier", *({"cv": ["--cv"], "lettre": ["--lettre"]}.get(nom, []))], {"en": "Here we go.", "es": "Vamos allá.", "ar": "هيا بنا."}[c])
            if nom == "clef": return A(nom, ["djet-clef"], {"en": "Opening The Key.", "es": "Abro La Llave.", "ar": "أفتح المفتاح."}[c])
            if nom == "loupe": return A(nom, ["djet-loupe", m["q"].strip()], {"en": "Here is what I found.", "es": "Esto es lo que encuentro.", "ar": "هذا ما وجدته."}[c])
            if nom == "jouer": return A(nom, ["djet-arcade", "--jouer", m["q"].strip()], R[nom])
            if nom in ("chercher", "ouvrir"):
                q = m["q"].strip()
                if nom == "chercher": return A("chercher:" + q, ["xdg-open", "https://duckduckgo.com/?q=" + urllib.parse.quote(q)], R[nom].format(q=q))
                q = re.sub(ARTICLES[c], "", q); cmd, _ = lance(SYN[c].get(q, q), applis() if liste is None else liste)
                
                if not cmd and c == "ar" and proche(t) != t and proche(proche(t)) == proche(t) and plat(proche(t)) != plat(t): return comprendre(proche(t), liste)
                return A("ouvrir:" + q, cmd, R["ouvrir"].format(q=q)) if cmd else A("inconnu:" + q, None, R["inconnu"].format(q=q))
            if nom == "heure": h = time.localtime(); return A(nom, None, {"en": time.strftime("It is %-I %M %p."), "es": f"Son las {h.tm_hour} y {h.tm_min}.", "ar": f"الساعة {h.tm_hour} و {h.tm_min} دقيقة."}[c])
            if nom == "date":
                h = time.localtime(); J = {"en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday", "es": "lunes martes miércoles jueves viernes sábado domingo", "ar": "الاثنين الثلاثاء الأربعاء الخميس الجمعة السبت الأحد"}[c].split()[h.tm_wday]
                M = {"en": "January February March April May June July August September October November December", "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre", "ar": "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر"}[c].split()[h.tm_mon - 1]
                return A(nom, None, {"en": f"Today is {J}, {M} {h.tm_mday}.", "es": f"Hoy es {J}, {h.tm_mday} de {M}.", "ar": f"اليوم {J} {h.tm_mday} {M}."}[c])
            s = nom[-1]
            if nom[:-1] == "volume": return A(nom, ["sh", "-c", f"wpctl set-mute {VOL} 0; wpctl set-volume -l 1 {VOL} {nombre(p, c) or 15}%{s}"], R["plus" if s == "+" else "moins"])
            if nom[:-1] == "luminosite": return A(nom, ["sh", "-c", f"f=$(xfpm-power-backlight-helper --get-brightness 2>/dev/null) && m=$(xfpm-power-backlight-helper --get-max-brightness) && v=$((f {s} m / 6)) && [ $v -lt 1 ] && v=1; [ $v -gt $m ] && v=$m; pkexec $(command -v xfpm-power-backlight-helper) --set-brightness $v"], R["lum"])
            cmd, rep, sur = {"annuler": (None, "annuler", 0), "eteindre": (["systemctl", "poweroff"], nom, 1), "redemarrer": (["systemctl", "reboot"], nom, 1), "veille": (["systemctl", "suspend"], nom, 0), "verrouiller": (["xflock4"], nom, 0), "muet": (["wpctl", "set-mute", VOL, "1"], nom, 0), "son": (["wpctl", "set-mute", VOL, "0"], nom, 0),
                "capture": (["sh", "-c", 'xfce4-screenshooter -f -s "$(xdg-user-dir PICTURES)"'], nom, 0), "jeu-on": (["djet-jeu", "on"], "jeu1", 0), "jeu-off": (["djet-jeu", "off"], "jeu0", 0), "theme-clair": (["djet-style", "theme", "clair"], "clair", 0), "theme-sombre": (["djet-style", "theme", "sombre"], "sombre", 0),
                "rendezvous": (["djet-plume", "--ajouter", "--dire", t], nom, 0), "programme": (["djet-plume", "--dire", "2" if re.search(r"tomorrow|manana|غدا", p) else "1" if re.search(r"today|hoy|اليوم", p) else "7"], nom, 0), "filmer": (["djet-studio", "--filmer"], "filmer", 0), "filmer-stop": (["djet-studio", "--arreter"], "filmerstop", 0), "meteo": (["djet-majordome", "--meteo", "--dire"], nom, 0), "journee": (["djet-majordome", "--dire"], nom, 0), "apayer": (["djet-tresor", "--a-payer", "--dire"], nom, 0), "budget": (["djet-tresor", "--mois", "--dire"], nom, 0), "dictee": (["djet-copiste", "--dicter"], nom, 0), "copiste": (["djet-copiste"], nom, 0), "sauvegarde": (["djet-sauvegarde"], nom, 0), "sante": (["djet-guetteur"], nom, 0), "maj": (["djet-maj"], nom, 0)}[nom]
            return A(nom, cmd, R[rep], bool(sur))
        return question if cerveau and len(p.split()) > 2 and not re.search(PANNE[c], p) else A("aide", ["djet-aide", "--dire", t], R["aide"])
    return comprendre, (lambda: ORDRES[c]), (lambda t: " ".join(m for m in plat(t).split() if m not in VIDES[c]))
