# produit files/langues/*.json : français → anglais, espagnol, arabe
import json
L = """
Bienvenue dans DjetOS|Welcome to DjetOS|Bienvenido a DjetOS|مرحبًا بك في DjetOS
Tu essaies DjetOS sans rien installer.|You are trying DjetOS without installing anything.|Estás probando DjetOS sin instalar nada.|أنت تجرّب DjetOS دون تثبيت أي شيء.
Prépare ton ordinateur en quelques clics.|Get your computer ready in a few clicks.|Prepara tu ordenador en unos clics.|جهّز حاسوبك ببضع نقرات.
Installer DjetOS|Install DjetOS|Instalar DjetOS|تثبيت DjetOS
Logiciels|Software|Programas|البرامج
Apparence|Appearance|Apariencia|المظهر
Entretien|Maintenance|Mantenimiento|الصيانة
Connexion|Connect|Conexión|الاتصال
Tu utilises ton ordinateur pour…|You use your computer for…|Usas tu ordenador para…|تستخدم حاسوبك من أجل…
Bureau et études|Office and study|Oficina y estudios|المكتب والدراسة
Courrier, scanner, imprimante|Mail, scanner, printer|Correo, escáner, impresora|البريد والماسح الضوئي والطابعة
Création|Creation|Creación|الإبداع
Jeu|Gaming|Juegos|الألعاب
Développement|Development|Programación|البرمجة
Git, Python, compilateurs, éditeur Geany|Git, Python, compilers, Geany editor|Git, Python, compiladores, editor Geany|‏Git وPython ومترجمات ومحرر Geany
Enfants et école|Children and school|Niños y colegio|الأطفال والمدرسة
Installer les logiciels cochés|Install the selected software|Instalar lo seleccionado|تثبيت البرامج المحددة
Coche au moins un profil|Select at least one profile|Marca al menos un perfil|حدّد ملفًا واحدًا على الأقل
Ton bureau|Your desktop|Tu escritorio|سطح مكتبك
Classique|Classic|Clásico|كلاسيكي
Une barre en bas,\\ncomme sous Windows|A bar at the bottom,\\nlike Windows|Una barra abajo,\\ncomo en Windows|شريط في الأسفل\\nمثل Windows
Dock|Dock|Dock|رصيف
Barre en haut et dock,\\ncomme sur Mac|Top bar and dock,\\nlike a Mac|Barra arriba y dock,\\ncomo en Mac|شريط علوي ورصيف\\nمثل Mac
Minimal|Minimal|Mínimo|بسيط
Une fine barre,\\nle reste pour toi|One thin bar,\\nthe rest is yours|Una barra fina,\\nel resto es tuyo|شريط رفيع\\nوالباقي لك
Tes couleurs|Your colours|Tus colores|ألوانك
Sombre|Dark|Oscuro|داكن
Clair|Light|Claro|فاتح
Grand texte contrasté|Large, high-contrast text|Texto grande y contrastado|نص كبير عالي التباين
Affichage normal|Normal display|Pantalla normal|العرض العادي
Mode jeu|Game mode|Modo juego|وضع اللعب
Coupe les effets et les notifications, pousse les performances|Turns off effects and notifications, boosts performance|Quita efectos y notificaciones, sube el rendimiento|يوقف المؤثرات والإشعارات ويرفع الأداء
Un problème ?|A problem?|¿Un problema?|هل لديك مشكلة؟
Demander à la voix, l'aide de DjetOS|Ask the Voice, DjetOS help|Pregunta a la Voz, la ayuda de DjetOS|اسأل «الصوت»، مساعد DjetOS
Créer un point de retour|Create a restore point|Crear un punto de restauración|إنشاء نقطة استعادة
Mettre à jour|Update|Actualizar|تحديث
Installer les pilotes|Install drivers|Instalar controladores|تثبيت التعريفات
Revenir en arrière…|Go back…|Volver atrás…|الرجوع إلى الوراء…
Vérifier mon matériel|Check my hardware|Revisar mi equipo|فحص العتاد
Réparer un PC qui ne démarre plus|Repair a PC that won't start|Reparar un PC que no arranca|إصلاح حاسوب لا يُقلع
Bilan du matériel|Hardware report|Informe del equipo|تقرير العتاد
Installation|Installation|Instalación|التثبيت
Prêt|Ready|Listo|جاهز
 en cours…| in progress…| en curso…| قيد التنفيذ…
 : terminé|: done|: terminado|: تم
 : échec, voir le détail ci-dessous|: failed, see details below|: error, mira el detalle abajo|: فشل، انظر التفاصيل أدناه
Afficher cette fenêtre à chaque démarrage|Show this window at every start|Mostrar esta ventana al iniciar|إظهار هذه النافذة عند كل بدء
Ton téléphone|Your phone|Tu teléfono|هاتفك
Installe KDE Connect sur ton téléphone, sur le même Wi-Fi : fichiers, notifications et presse-papiers passent de l'un à l'autre.|Install KDE Connect on your phone, on the same Wi-Fi: files, notifications and clipboard are shared.|Instala KDE Connect en tu teléfono, en la misma Wi-Fi: archivos, notificaciones y portapapeles se comparten.|ثبّت KDE Connect على هاتفك وعلى شبكة Wi-Fi نفسها: تنتقل الملفات والإشعارات والحافظة بينهما.
Relier mon téléphone|Link my phone|Conectar mi teléfono|ربط هاتفي
Tes fichiers|Your files|Tus archivos|ملفاتك
Copie tes fichiers sur un disque externe ou une clé USB, chaque jour si tu veux.|Copy your files to an external drive or USB stick, every day if you like.|Copia tus archivos a un disco externo o memoria USB, cada día si quieres.|انسخ ملفاتك إلى قرص خارجي أو مفتاح USB، كل يوم إن أردت.
Branche un disque ou une clé USB et choisis-le. Tes documents, images, musiques, vidéos et téléchargements y sont copiés tels quels, sans mot de passe.|Plug in a drive or USB stick and choose it. Your documents, pictures, music, videos and downloads are copied as they are, without a password.|Conecta un disco o memoria USB y elígelo. Tus documentos, imágenes, música, vídeos y descargas se copian tal cual, sin contraseña.|وصّل قرصًا أو مفتاح USB واختره. تُنسخ مستنداتك وصورك وموسيقاك وفيديوهاتك وتنزيلاتك كما هي، دون كلمة مرور.
Choisir le disque|Choose the drive|Elegir el disco|اختيار القرص
Sauvegarder maintenant|Back up now|Guardar ahora|نسخ الآن
Récupérer mes fichiers|Recover my files|Recuperar mis archivos|استعادة ملفاتي
Sauvegarder chaque jour quand le disque est branché|Back up every day when the drive is plugged in|Guardar cada día cuando el disco esté conectado|نسخ كل يوم عندما يكون القرص موصولًا
Dernière sauvegarde : |Last backup: |Última copia: |آخر نسخة: 
Aucune sauvegarde pour l'instant|No backup yet|Aún no hay copias|لا توجد نسخة بعد
Choisis d'abord un disque.|Choose a drive first.|Elige primero un disco.|اختر قرصًا أولًا.
Copie en cours, ne débranche pas le disque…|Copying, do not unplug the drive…|Copiando, no desconectes el disco…|جارٍ النسخ، لا تفصل القرص…
Terminé. Tu peux éjecter le disque.|Done. You can eject the drive.|Hecho. Puedes expulsar el disco.|تم. يمكنك إخراج القرص.
Échec : |Failed: |Error: |فشل: 
Il n'y a pas assez de place sur ce disque.|There is not enough space on this drive.|No hay espacio suficiente en este disco.|لا توجد مساحة كافية على هذا القرص.
Aucune sauvegarde trouvée sur ce disque.|No backup found on this drive.|No se encontró ninguna copia en este disco.|لم يُعثر على نسخة في هذا القرص.
Sauvegarder mes fichiers|Back up my files|Guardar mis archivos|نسخ ملفاتي احتياطيًا
Tes réglages|Your settings|Tus ajustes|إعداداتك
Emporte ton bureau (barre, couleurs, raccourcis) sur un autre PC DjetOS.|Take your desktop (bars, colours, shortcuts) to another DjetOS PC.|Lleva tu escritorio (barras, colores, atajos) a otro PC con DjetOS.|انقل سطح مكتبك (الشريط والألوان والاختصارات) إلى حاسوب DjetOS آخر.
Exporter mes réglages|Export my settings|Exportar mis ajustes|تصدير إعداداتي
Importer des réglages|Import settings|Importar ajustes|استيراد إعدادات
La voix, l'aide de DjetOS|The Voice, DjetOS help|La Voz, la ayuda de DjetOS|الصوت، مساعد DjetOS
Que se passe-t-il ?|What is happening?|¿Qué ocurre?|ما المشكلة؟
Écris comme tu parles : « je n'ai plus de son »|Write as you speak: "I have no sound"|Escribe como hablas: «no tengo sonido»|اكتب كما تتكلم: «لا يوجد صوت»
Aide-moi|Help me|Ayúdame|ساعدني
Lire les réponses à voix haute|Read answers aloud|Leer las respuestas en voz alta|قراءة الإجابات بصوت عالٍ
Ou choisis un problème courant :|Or pick a common problem:|O elige un problema común:|أو اختر مشكلة شائعة:
Je n'ai pas compris. Essaie avec un mot simple : son, Wi-Fi, imprimante, lent, écran…|I didn't understand. Try a simple word: sound, Wi-Fi, printer, slow, screen…|No lo he entendido. Prueba con una palabra: sonido, Wi-Fi, impresora, lento, pantalla…|لم أفهم. جرّب كلمة بسيطة: صوت، واي فاي، طابعة، بطيء، شاشة…
Voir tous les problèmes|See all problems|Ver todos los problemas|عرض كل المشاكل
Retour|Back|Volver|رجوع
c'est fait.|done.|hecho.|تم.
ça n'a pas marché. |it did not work. |no ha funcionado. |لم ينجح الأمر. 
Je n'ai pas de son|I have no sound|No tengo sonido|لا يوجد صوت
Je n'ai pas Internet ou de Wi-Fi|I have no Internet or Wi-Fi|No tengo Internet ni Wi-Fi|لا يوجد إنترنت أو واي فاي
Le Bluetooth ne marche pas|Bluetooth doesn't work|El Bluetooth no funciona|البلوتوث لا يعمل
Mon ordinateur est lent|My computer is slow|Mi ordenador va lento|حاسوبي بطيء
Mon disque est plein|My disk is full|Mi disco está lleno|القرص ممتلئ
Une mise à jour a échoué|An update failed|Una actualización ha fallado|فشل التحديث
Ça marchait avant, plus maintenant|It used to work, not any more|Antes funcionaba, ahora no|كان يعمل من قبل والآن لا
L'imprimante n'imprime pas|The printer won't print|La impresora no imprime|الطابعة لا تطبع
L'écran est trop petit, flou ou noir|The screen is too small, blurry or black|La pantalla se ve pequeña, borrosa o negra|الشاشة صغيرة أو ضبابية أو سوداء
Une application est bloquée|An application is frozen|Una aplicación está bloqueada|تطبيق متوقف عن الاستجابة
L'heure est fausse|The time is wrong|La hora está mal|الساعة غير صحيحة
Le clavier écrit les mauvaises lettres|The keyboard types the wrong letters|El teclado escribe letras equivocadas|لوحة المفاتيح تكتب حروفًا خاطئة
Ma clé USB n'apparaît pas|My USB stick doesn't show up|Mi memoria USB no aparece|مفتاح USB لا يظهر
J'ai du mal à lire l'écran|I find the screen hard to read|Me cuesta leer la pantalla|أجد صعوبة في قراءة الشاشة
Changer l'apparence|Change the look|Cambiar la apariencia|تغيير المظهر
Installer un jeu Windows|Install a Windows game|Instalar un juego de Windows|تثبيت لعبة Windows
Vérifier tout mon matériel|Check all my hardware|Revisar todo mi equipo|فحص كل العتاد
"""
MOTS = {  # mots reconnus par la voix, par fiche
 "Je n'ai pas de son": ("sound audio mute muted speaker headphones hear volume noise", "sonido audio silencio altavoz auriculares oir oigo volumen", "صوت سماعة سماعات أسمع مكتوم"),
 "Je n'ai pas Internet ou de Wi-Fi": ("internet wifi wi-fi network connection online web router", "internet wifi wi-fi red conexion web router", "انترنت إنترنت واي فاي شبكة اتصال"),
 "Le Bluetooth ne marche pas": ("bluetooth pair pairing earbuds controller wireless", "bluetooth emparejar cascos mando inalambrico", "بلوتوث اقتران لاسلكي"),
 "Mon ordinateur est lent": ("slow lag laggy freeze memory hot sluggish", "lento lenta va-lento tirones memoria calienta", "بطيء ثقيل ذاكرة ساخن"),
 "Mon disque est plein": ("disk full space storage clean trash", "disco lleno espacio almacenamiento limpiar papelera", "قرص ممتلئ مساحة تخزين تنظيف"),
 "Une mise à jour a échoué": ("update upgrade failed error package install broken", "actualizacion actualizar error fallo paquete instalar", "تحديث خطأ فشل تثبيت حزمة"),
 "Ça marchait avant, plus maintenant": ("before worked anymore undo restore back since yesterday", "antes funcionaba deshacer restaurar volver ayer", "كان يعمل استعادة رجوع أمس"),
 "L'imprimante n'imprime pas": ("printer print printing paper scanner scan", "impresora imprimir papel escaner", "طابعة طباعة ورق ماسح"),
 "L'écran est trop petit, flou ou noir": ("screen resolution display blurry monitor black graphics nvidia brightness", "pantalla resolucion borrosa monitor negra grafica nvidia brillo", "شاشة دقة ضبابي سوداء سطوع"),
 "Une application est bloquée": ("application app program window frozen stuck crash respond close", "aplicacion programa ventana bloqueada colgada responde cerrar", "تطبيق برنامج نافذة متوقف إغلاق"),
 "L'heure est fausse": ("time date clock timezone wrong-time", "hora fecha reloj zona horaria", "ساعة وقت تاريخ"),
 "Le clavier écrit les mauvaises lettres": ("keyboard key letter layout qwerty azerty accent typing", "teclado tecla letra distribucion qwerty acento escribe", "لوحة مفاتيح حرف حروف"),
 "Ma clé USB n'apparaît pas": ("usb stick drive external card sd plug", "usb memoria pendrive externo tarjeta sd", "مفتاح usb خارجي بطاقة"),
 "J'ai du mal à lire l'écran": ("read big bigger small text vision contrast blind accessibility font", "leer grande pequeno texto vista contraste accesibilidad letra", "قراءة نص كبير صغير تباين بصر"),
 "Changer l'apparence": ("theme look colour color background desktop dark light mac", "tema apariencia color fondo escritorio claro oscuro mac", "مظهر لون خلفية سمة"),
 "Ouvrir un logiciel Windows": ("software program exe msi windows wine open office photoshop setup", "programa exe msi windows wine abrir office photoshop setup", "برنامج برامج ويندوز exe msi windows"),
 "Installer un jeu Windows": ("game play steam proton windows epic", "juego jugar steam proton exe windows epic", "لعبة ألعاب لعب steam windows"),
 "Vérifier tout mon matériel": ("hardware check diagnostic webcam camera microphone battery laptop sleep", "equipo hardware revisar camara microfono bateria portatil suspender", "عتاد فحص كاميرا ميكروفون بطارية"),
}
EXPL = {  # explications de la voix
 "Je n'ai pas de son": ("The sound may be muted or sent to the wrong output. I can turn it back on at 60%. If that is not enough, choose another output in the settings.", "Puede que el sonido esté silenciado o vaya a otra salida. Puedo reactivarlo al 60 %. Si no basta, elige otra salida en los ajustes.", "قد يكون الصوت مكتومًا أو موجهًا إلى مخرج خاطئ. يمكنني إعادته إلى 60٪. إن لم يكفِ ذلك فاختر مخرجًا آخر من الإعدادات."),
 "Je n'ai pas Internet ou de Wi-Fi": ("Check that your router is on. I can restart the connection. To pick a Wi-Fi network, click the network icon in the bar.", "Comprueba que el router esté encendido. Puedo reiniciar la conexión. Para elegir una red, pulsa el icono de red de la barra.", "تأكد من أن جهاز التوجيه يعمل. يمكنني إعادة تشغيل الاتصال. لاختيار شبكة انقر على أيقونة الشبكة في الشريط."),
 "Le Bluetooth ne marche pas": ("Put your device in pairing mode, then search for it. I can turn Bluetooth back on.", "Pon tu dispositivo en modo emparejamiento y búscalo. Puedo volver a encender el Bluetooth.", "ضع جهازك في وضع الاقتران ثم ابحث عنه. يمكنني تشغيل البلوتوث من جديد."),
 "Mon ordinateur est lent": ("A program may be using all the memory or processor. Here are the biggest ones. Game mode also turns off visual effects.", "Quizá un programa ocupa toda la memoria o el procesador. Estos son los que más gastan. El modo juego también quita los efectos.", "قد يستهلك برنامج ما كل الذاكرة أو المعالج. هذه أكثرها استهلاكًا. وضع اللعب يوقف أيضًا المؤثرات البصرية."),
 "Mon disque est plein": ("I can empty the trash and old update files. Your documents are not touched, but the trash is emptied for good.", "Puedo vaciar la papelera y los restos de actualizaciones. Tus documentos no se tocan, pero la papelera se vacía para siempre.", "يمكنني إفراغ سلة المهملات وملفات التحديث القديمة. لن تُمس مستنداتك، لكن السلة تُفرغ نهائيًا."),
 "Une mise à jour a échoué": ("An installation was probably interrupted. I can finish it and repair the packages.", "Seguramente se interrumpió una instalación. Puedo terminarla y reparar los paquetes.", "على الأرجح انقطع تثبيت ما. يمكنني إكماله وإصلاح الحزم."),
 "Ça marchait avant, plus maintenant": ("You can put the system back as it was at a restore point. Your documents stay in place.", "Puedes devolver el sistema a un punto de restauración. Tus documentos se quedan en su sitio.", "يمكنك إعادة النظام إلى نقطة استعادة سابقة. تبقى مستنداتك في مكانها."),
 "L'imprimante n'imprime pas": ("Turn the printer on and plug it in, or connect it to the same Wi-Fi. It is often found automatically.", "Enciende la impresora y conéctala, o ponla en la misma Wi-Fi. Suele aparecer sola.", "شغّل الطابعة ووصّلها، أو اربطها بشبكة Wi-Fi نفسها. غالبًا ما تُكتشف تلقائيًا."),
 "L'écran est trop petit, flou ou noir": ("Set the image size in the display settings. With an NVIDIA card, install the recommended driver and restart.", "Ajusta la resolución en los ajustes de pantalla. Con una tarjeta NVIDIA, instala el controlador recomendado y reinicia.", "اضبط حجم الصورة من إعدادات الشاشة. مع بطاقة NVIDIA ثبّت التعريف الموصى به ثم أعد التشغيل."),
 "Une application est bloquée": ("Click the button, then the frozen window: it will be closed. Unsaved work is lost.", "Pulsa el botón y luego la ventana bloqueada: se cerrará. Lo no guardado se pierde.", "انقر على الزر ثم على النافذة المتوقفة وسيتم إغلاقها. يضيع ما لم يُحفظ."),
 "L'heure est fausse": ("The time sets itself over the Internet. I can restart that.", "La hora se ajusta sola por Internet. Puedo reiniciar el ajuste.", "تُضبط الساعة تلقائيًا عبر الإنترنت. يمكنني إعادة تشغيل ذلك."),
 "Le clavier écrit les mauvaises lettres": ("Your keyboard is probably set to another language.", "Tu teclado estará configurado en otro idioma.", "لوحة المفاتيح مضبوطة على الأرجح على لغة أخرى."),
 "Ma clé USB n'apparaît pas": ("Unplug it, wait 5 seconds and plug it into another port.", "Desconéctala, espera 5 segundos y prueba otro puerto.", "افصله وانتظر 5 ثوانٍ ثم وصّله بمنفذ آخر."),
 "J'ai du mal à lire l'écran": ("I can enlarge the text and increase contrast, or read the screen aloud.", "Puedo agrandar el texto y aumentar el contraste, o leer la pantalla en voz alta.", "يمكنني تكبير النص وزيادة التباين، أو قراءة الشاشة بصوت عالٍ."),
 "Changer l'apparence": ("Pick the layout and colours you like.", "Elige la disposición y los colores que te gusten.", "اختر التخطيط والألوان التي تعجبك."),
 "Ouvrir un logiciel Windows": ("Double-click the .exe or .msi file. The first time, DjetOS installs Wine, the translator it needs. Many programs work, not all.", "Haz doble clic en el archivo .exe o .msi. La primera vez, DjetOS instala Wine, el traductor necesario. Muchos programas funcionan, no todos.", "انقر مرتين على ملف .exe أو .msi. في المرة الأولى يثبّت DjetOS برنامج Wine اللازم. تعمل برامج كثيرة وليس كلها."),
 "Installer un jeu Windows": ("Install Steam with the Gaming profile. In Steam, turn on Proton under Settings, Compatibility. Some online games with anti-cheat do not run on Linux.", "Instala Steam con el perfil Juegos. En Steam, activa Proton en Parámetros, Compatibilidad. Algunos juegos en línea con antitrampas no funcionan en Linux.", "ثبّت Steam من ملف الألعاب. فعّل Proton من إعدادات Steam ثم التوافق. بعض الألعاب عبر الإنترنت ذات الحماية من الغش لا تعمل على Linux."),
 "Vérifier tout mon matériel": ("I check every component and point out the ones that need a driver.", "Reviso todos los componentes y señalo los que necesitan un controlador.", "أفحص كل المكونات وأشير إلى ما يحتاج إلى تعريف."),
}
BOUTONS = """
Remettre le son|Restore sound|Reactivar el sonido|إعادة الصوت
Choisir la sortie|Choose output|Elegir la salida|اختيار المخرج
Relancer la connexion|Restart connection|Reiniciar la conexión|إعادة تشغيل الاتصال
Réglages réseau|Network settings|Ajustes de red|إعدادات الشبكة
Tester mon PC|Test my PC|Probar mi PC|اختبار جهازي
L'image|The picture|La imagen|الصورة
L'image est-elle nette, à la bonne taille et sans clignotement ?|Is the picture sharp, the right size and free of flicker?|¿La imagen es nítida, del tamaño correcto y sin parpadeos?|هل الصورة واضحة وبالحجم الصحيح ودون وميض؟
Le son|Sound|El sonido|الصوت
Tu dois entendre trois notes : à gauche, à droite, puis des deux côtés. Les entends-tu ?|You should hear three notes: left, right, then both sides. Do you hear them?|Deberías oír tres notas: izquierda, derecha y luego ambos lados. ¿Las oyes?|ستسمع ثلاث نغمات: يسارًا ثم يمينًا ثم من الجانبين. هل تسمعها؟
Jouer le son|Play the sound|Reproducir el sonido|تشغيل الصوت
Le micro|Microphone|El micrófono|الميكروفون
Clique, parle pendant 4 secondes, puis réécoute-toi. T'entends-tu ?|Click, speak for 4 seconds, then listen. Do you hear yourself?|Haz clic, habla 4 segundos y escúchate. ¿Te oyes?|انقر وتكلم أربع ثوانٍ ثم استمع. هل تسمع نفسك؟
Enregistrer ma voix|Record my voice|Grabar mi voz|تسجيل صوتي
Parle maintenant…|Speak now…|Habla ahora…|تكلم الآن…
Écoute…|Listen…|Escucha…|استمع…
Le Wi-Fi|Wi-Fi|El Wi-Fi|الواي فاي
Connecte-toi à ton Wi-Fi avec l'icône en bas à droite, puis clique. Le Wi-Fi marche-t-il ?|Connect to your Wi-Fi with the icon at the bottom right, then click. Does Wi-Fi work?|Conéctate a tu Wi-Fi con el icono de abajo a la derecha y haz clic. ¿Funciona?|اتصل بالواي فاي من الأيقونة أسفل اليمين ثم انقر. هل يعمل؟
Vérifier le Wi-Fi|Check Wi-Fi|Comprobar el Wi-Fi|فحص الواي فاي
Le Bluetooth|Bluetooth|El Bluetooth|البلوتوث
Si tu as un casque ou une manette, essaie de l'associer. Est-ce que ça marche ?|If you have a headset or controller, try pairing it. Does it work?|Si tienes auriculares o un mando, intenta emparejarlos. ¿Funciona?|إن كان لديك سماعة أو يد تحكم فحاول إقرانها. هل يعمل؟
Vérifier le Bluetooth|Check Bluetooth|Comprobar el Bluetooth|فحص البلوتوث
La caméra|Camera|La cámara|الكاميرا
La caméra s'ouvre pendant 8 secondes. Te vois-tu ?|The camera opens for 8 seconds. Do you see yourself?|La cámara se abre 8 segundos. ¿Te ves?|تُفتح الكاميرا ثماني ثوانٍ. هل ترى نفسك؟
Ouvrir la caméra|Open the camera|Abrir la cámara|فتح الكاميرا
Le clavier et le pavé tactile|Keyboard and touchpad|El teclado y el panel táctil|لوحة المفاتيح ولوحة اللمس
Écris « éàç@ » dans la case, puis essaie de cliquer et de faire défiler. Tout répond bien ?|Type a few letters and @ in the box, then try clicking and scrolling. Does everything respond?|Escribe unas letras y @ en la casilla, luego prueba a hacer clic y desplazarte. ¿Todo responde?|اكتب بعض الحروف و@ في الخانة ثم جرّب النقر والتمرير. هل يستجيب كل شيء؟
La luminosité|Brightness|El brillo|السطوع
Essaie les touches de luminosité et de volume du clavier. Marchent-elles ?|Try the brightness and volume keys. Do they work?|Prueba las teclas de brillo y volumen. ¿Funcionan?|جرّب أزرار السطوع والصوت. هل تعمل؟
Quelques questions, environ 5 minutes. Rien n'est installé et tes fichiers ne sont pas touchés.|A few questions, about 5 minutes. Nothing is installed and your files are not touched.|Unas preguntas, unos 5 minutos. No se instala nada y no se tocan tus archivos.|بضعة أسئلة، نحو خمس دقائق. لا يُثبّت شيء ولا تُمس ملفاتك.
À la fin, tu obtiens un bilan à photographier.|At the end, you get a report to photograph.|Al final obtienes un informe para fotografiar.|في النهاية تحصل على تقرير لتصويره.
Commencer|Start|Empezar|ابدأ
Oui, ça marche|Yes, it works|Sí, funciona|نعم، يعمل
Non|No|No|لا
Je n'en ai pas|I don't have one|No tengo|ليس لدي
Passer|Skip|Omitir|تخطٍّ
Bilan en cours…|Preparing the report…|Preparando el informe…|جارٍ إعداد التقرير…
C'est fini, merci !|All done, thank you!|¡Listo, gracias!|انتهى، شكرًا!
Photographie cet écran, ou scanne le code pour envoyer le bilan sur GitHub. Il y sera public : il contient ton matériel, pas ton nom ni tes fichiers.|Photograph this screen, or scan the code to send the report to GitHub. It will be public there: it contains your hardware, not your name or files.|Fotografía esta pantalla o escanea el código para enviar el informe a GitHub. Allí será público: contiene tu hardware, no tu nombre ni tus archivos.|صوّر هذه الشاشة أو امسح الرمز لإرسال التقرير إلى GitHub. سيكون علنيًا: يحوي مواصفات جهازك لا اسمك ولا ملفاتك.
Enregistrer le bilan…|Save the report…|Guardar el informe…|حفظ التقرير…
Dernier essai : la veille|Last test: sleep|Última prueba: suspensión|الاختبار الأخير: السكون
La veille|Sleep|La suspensión|السكون
Photographie d'abord le bilan. Le PC va s'endormir : attends 10 secondes, puis appuie sur une touche ou sur le bouton d'allumage.|Photograph the report first. The PC will sleep: wait 10 seconds, then press a key or the power button.|Fotografía primero el informe. El PC se suspenderá: espera 10 segundos y pulsa una tecla o el botón de encendido.|صوّر التقرير أولًا. سينام الجهاز: انتظر عشر ثوانٍ ثم اضغط مفتاحًا أو زر التشغيل.
S'il ne se réveille pas, garde le bouton d'allumage appuyé 10 secondes et dis-le dans ton message.|If it does not wake up, hold the power button for 10 seconds and mention it in your message.|Si no despierta, mantén pulsado el botón de encendido 10 segundos y dilo en tu mensaje.|إن لم يستيقظ فاضغط زر التشغيل عشر ثوانٍ واذكر ذلك في رسالتك.
Endormir le PC|Put the PC to sleep|Suspender el PC|تنويم الجهاز
L'image, le son et le Wi-Fi sont-ils revenus ?|Did the picture, sound and Wi-Fi come back?|¿Volvieron la imagen, el sonido y el Wi-Fi?|هل عادت الصورة والصوت والواي فاي؟
Logiciels Windows|Windows software|Programas de Windows|برامج ويندوز
Tes logiciels Windows|Your Windows software|Tus programas de Windows|برامج ويندوز الخاصة بك
Double-clique sur un fichier .exe ou .msi : DjetOS s'occupe du reste. Tous ne sont pas compatibles.|Double-click an .exe or .msi file and DjetOS does the rest. Not all are compatible.|Haz doble clic en un archivo .exe o .msi: DjetOS hace el resto. No todos son compatibles.|انقر مرتين على ملف .exe أو .msi وسيتكفل DjetOS بالباقي. ليست كلها متوافقة.
Ouvrir un logiciel Windows|Open a Windows program|Abrir un programa de Windows|فتح برنامج ويندوز
Impossible sur cet ordinateur|Not possible on this computer|Imposible en este ordenador|غير ممكن على هذا الجهاز
Les logiciels Windows demandent un PC à processeur Intel ou AMD.|Windows software needs a PC with an Intel or AMD processor.|Los programas de Windows necesitan un PC con procesador Intel o AMD.|تحتاج برامج ويندوز إلى جهاز بمعالج Intel أو AMD.
Il manque Wine, le traducteur qui fait tourner les programmes Windows. Je peux l'installer : environ 1 Go, une seule fois.|Wine, the translator that runs Windows programs, is missing. I can install it: about 1 GB, only once.|Falta Wine, el traductor que ejecuta programas de Windows. Puedo instalarlo: alrededor de 1 GB, una sola vez.|ينقص Wine، المترجم الذي يشغّل برامج ويندوز. يمكنني تثبيته: نحو 1 غيغابايت، مرة واحدة.
Beaucoup de logiciels marchent, pas tous. Les gros jeux passent mieux par Steam.|Many programs work, not all. Big games run better through Steam.|Muchos programas funcionan, no todos. Los juegos grandes van mejor con Steam.|تعمل برامج كثيرة وليس كلها. الألعاب الكبيرة أفضل عبر Steam.
Installer|Install|Instalar|تثبيت
Annuler|Cancel|Cancelar|إلغاء
Fermer|Close|Cerrar|إغلاق
Impossible d'ouvrir ce fichier|This file cannot be opened|No se puede abrir este archivo|تعذّر فتح هذا الملف
Ce fichier n'est pas un programme Windows valide. Télécharge-le de nouveau.|This file is not a valid Windows program. Download it again.|Este archivo no es un programa de Windows válido. Descárgalo de nuevo.|هذا الملف ليس برنامج ويندوز صالحًا. نزّله من جديد.
Ce programme est fait pour les PC Windows ARM. Cherche une version x64 ou x86.|This program is for ARM Windows PCs. Look for an x64 or x86 version.|Este programa es para PC Windows ARM. Busca una versión x64 o x86.|هذا البرنامج لأجهزة ويندوز ARM. ابحث عن نسخة x64 أو x86.
Ouvrir ce programme Windows ?|Open this Windows program?|¿Abrir este programa de Windows?|هل تريد فتح برنامج ويندوز هذا؟
Il aura accès à tes fichiers. N'ouvre que les programmes dont tu connais la provenance.|It will have access to your files. Only open programs whose source you know.|Tendrá acceso a tus archivos. Abre solo programas cuyo origen conozcas.|سيتمكن من الوصول إلى ملفاتك. لا تفتح إلا البرامج التي تعرف مصدرها.
Ouvrir|Open|Abrir|فتح
Installation en cours…|Installing…|Instalando…|جارٍ التثبيت…
Quelques minutes selon ta connexion.|A few minutes depending on your connection.|Unos minutos según tu conexión.|بضع دقائق حسب اتصالك.
L'installation n'a pas abouti|The installation did not finish|La instalación no terminó|لم يكتمل التثبيت
Vérifie ta connexion Internet, puis réessaie.|Check your Internet connection, then try again.|Comprueba tu conexión a Internet e inténtalo de nuevo.|تحقق من اتصالك بالإنترنت ثم أعد المحاولة.
Ouverture…|Opening…|Abriendo…|جارٍ الفتح…
La première fois, la préparation prend une à deux minutes.|The first time, preparation takes one to two minutes.|La primera vez, la preparación tarda uno o dos minutos.|في المرة الأولى يستغرق الإعداد دقيقة أو دقيقتين.
Le programme s'est arrêté|The program stopped|El programa se detuvo|توقف البرنامج
Il n'est peut-être pas compatible avec Wine. Cherche une version pour Linux dans la boutique, ou une autre version du logiciel.|It may not be compatible with Wine. Look for a Linux version in the store, or another version of the program.|Quizá no sea compatible con Wine. Busca una versión para Linux en la tienda u otra versión del programa.|قد لا يكون متوافقًا مع Wine. ابحث عن نسخة لينكس في المتجر أو نسخة أخرى من البرنامج.
Double-clique sur un fichier .exe ou .msi pour l'ouvrir. Les logiciels installés apparaissent dans le menu, rubrique Wine.|Double-click an .exe or .msi file to open it. Installed programs appear in the menu, under Wine.|Haz doble clic en un archivo .exe o .msi para abrirlo. Los programas instalados aparecen en el menú, sección Wine.|انقر مرتين على ملف .exe أو .msi لفتحه. تظهر البرامج المثبتة في القائمة ضمن قسم Wine.
Choisir un programme…|Choose a program…|Elegir un programa…|اختيار برنامج…
Désinstaller un logiciel|Uninstall a program|Desinstalar un programa|إزالة برنامج
Réglages de Wine|Wine settings|Ajustes de Wine|إعدادات Wine
Nouveautés de DjetOS|What's new in DjetOS|Novedades de DjetOS|جديد DjetOS
DjetOS est à jour.|DjetOS is up to date.|DjetOS está al día.|DjetOS محدّث.
Mise à jour refusée : origine ou empreinte inattendue.|Update refused: unexpected source or fingerprint.|Actualización rechazada: origen o huella inesperados.|رُفض التحديث: مصدر أو بصمة غير متوقعة.
Voir|View|Ver|عرض
DjetOS a du nouveau|DjetOS has something new|DjetOS tiene novedades|لدى DjetOS جديد
Impossible de joindre le serveur des mises à jour.|Cannot reach the update server.|No se puede contactar con el servidor de actualizaciones.|تعذّر الوصول إلى خادم التحديثات.
Version installée : |Installed version: |Versión instalada: |النسخة المثبتة: 
Recherche…|Searching…|Buscando…|جارٍ البحث…
La mise à jour n'a pas abouti, rien n'est perdu. Réessaie plus tard.|The update did not finish, nothing is lost. Try again later.|La actualización no terminó, no se ha perdido nada. Inténtalo más tarde.|لم يكتمل التحديث ولم يُفقد شيء. أعد المحاولة لاحقًا.
C'est fait. Redémarre quand tu veux pour tout voir.|Done. Restart whenever you like to see everything.|Hecho. Reinicia cuando quieras para verlo todo.|تم. أعد التشغيل متى شئت لرؤية كل شيء.
Rallumer le Bluetooth|Turn on Bluetooth|Encender el Bluetooth|تشغيل البلوتوث
Chercher un appareil|Find a device|Buscar un dispositivo|البحث عن جهاز
Couper les effets|Turn off effects|Quitar los efectos|إيقاف المؤثرات
Vider la corbeille|Empty the trash|Vaciar la papelera|إفراغ السلة
Nettoyer les mises à jour|Clean up updates|Limpiar actualizaciones|تنظيف التحديثات
Réparer les logiciels|Repair software|Reparar los programas|إصلاح البرامج
Choisir un point de retour|Choose a restore point|Elegir un punto de restauración|اختيار نقطة استعادة
Ajouter une imprimante|Add a printer|Añadir una impresora|إضافة طابعة
Relancer l'impression|Restart printing|Reiniciar la impresión|إعادة تشغيل الطباعة
Réglages d'écran|Display settings|Ajustes de pantalla|إعدادات الشاشة
Fermer une fenêtre bloquée|Close a frozen window|Cerrar una ventana bloqueada|إغلاق نافذة متوقفة
Remettre à l'heure|Set the time|Poner en hora|ضبط الوقت
Remettre en français|Reset to French|Poner en francés|ضبط على الفرنسية
Réglages du clavier|Keyboard settings|Ajustes del teclado|إعدادات لوحة المفاتيح
Ouvrir les fichiers|Open files|Abrir los archivos|فتح الملفات
Lecture de l'écran|Screen reader|Lector de pantalla|قارئ الشاشة
Clavier à l'écran|On-screen keyboard|Teclado en pantalla|لوحة مفاتيح على الشاشة
Ouvrir l'assistant|Open the assistant|Abrir el asistente|فتح المساعد
Faire le bilan|Run the report|Hacer el informe|إعداد التقرير
"""
# les phrases ajoutées depuis la 13.3 : dix colonnes, une langue chacune (fr en es ar de it pt nl pl tr)
N = [l.split("|") for l in open("babel/phrases.txt").read().split("\n") if l.strip()]; assert all(len(x) == 10 for x in N), [x[0] for x in N if len(x) != 10]
for i, code in enumerate(("en", "es", "ar"), 1):
    d = {}
    for l in (L + BOUTONS + open("langues2.txt").read()).split("\n"):
        if l.count("|") == 3:
            c = l.split("|"); d[c[0].replace("\\n", "\n")] = c[i].replace("\\n", "\n")
        elif l.strip(): raise SystemExit("ligne mal formée : " + l)
    d.update({x[0]: x[i] for x in N})
    for k, v in MOTS.items(): d["mots:" + k] = v[i - 1]
    for k, v in EXPL.items(): d["expl:" + k] = v[i - 1]
    json.dump(d, open(f"files/langues/{code}.json", "w"), ensure_ascii=False, indent=1)
    print(code, len(d))

# les six autres langues ont chacune leur fichier, babel/XX.json ; une phrase qui n'y est pas encore sort en anglais
import re
E = json.load(open("files/langues/en.json"))
for i, code in enumerate(("de", "it", "pt", "nl", "pl", "tr"), 4):
    B = json.load(open(f"babel/{code}.json")) | {x[0]: x[i] for x in N}; f = lambda s: sorted(re.findall(r"\{\d\}", s))
    for k, v in B.items():
        if k in E and f(k) != f(v): raise SystemExit(f"{code} : {k}")
    json.dump({k: B.get(k, v) for k, v in E.items()}, open(f"files/langues/{code}.json", "w"), ensure_ascii=False, indent=1)
    m = [k for k in E if k not in B]; print(code, len(B), f"à traduire : {len(m)}" if m else "")
