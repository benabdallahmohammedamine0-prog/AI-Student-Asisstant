/**
 * Privacy policy and terms of use in the 6 languages (spec §10.3). These texts must be
 * reviewed by a lawyer before the public launch (Tunisian law 2004-63, GDPR): see
 * docs/legal.md. `{operator}` and `{contact}` come from LEGAL_OPERATOR and
 * LEGAL_CONTACT_EMAIL; they are never invented.
 */
import type { LanguageCode } from "@ai-study/shared";

export type LegalSection = { heading: string; paragraphs: string[] };
export type LegalDoc = { title: string; sections: LegalSection[] };
export type LegalTexts = {
  privacy: LegalDoc;
  terms: LegalDoc;
  updated: string;
  missing: string;
  draft: string;
  links: { privacy: string; terms: string };
  consent: string;
};

const fr: LegalTexts = {
  updated: "Version du 18 décembre 2026",
  missing: "[à compléter par l'exploitant avant la mise en ligne]",
  draft: "Texte en attente de relecture juridique.",
  links: { privacy: "Politique de confidentialité", terms: "Conditions d'utilisation" },
  consent: "En créant un compte, tu acceptes les {terms} et la {privacy}.",
  privacy: {
    title: "Politique de confidentialité",
    sections: [
      {
        heading: "Qui traite tes données",
        paragraphs: [
          "AI Study Assistant est exploité par {operator}. Pour toute question ou demande sur tes données : {contact}.",
        ],
      },
      {
        heading: "Ce que nous enregistrons",
        paragraphs: [
          "Ton compte : adresse email, prénom si tu le donnes, mot de passe chiffré (Argon2, jamais en clair), langues et préférences.",
          "Tes cours : les PDF que tu importes, le texte extrait, et ce qui est créé à partir d'eux (résumés, schémas, cartes mentales, quiz, flashcards, exports, tes modifications et tes scores), ainsi que tes questions au tuteur IA et ses réponses. Tu peux effacer une conversation à tout moment.",
          "Tes réponses aux flashcards : la date et la réponse choisie, pour calculer ton calendrier de révision, et seulement le tien. Elles sont effacées avec le cours.",
          "Le fonctionnement du service : nombre de générations par jour, erreurs techniques, adresse IP gardée peu de temps pour limiter les abus.",
        ],
      },
      {
        heading: "Le fournisseur d'IA",
        paragraphs: [
          "Pour créer un résumé, un schéma ou un quiz, le texte de ton cours (et rien d'autre : ni ton email ni ton nom) est envoyé à Google Gemini, un service situé hors de Tunisie. Pour le tuteur IA, ce sont ta question et les passages du cours les plus proches.",
          "Sur l'offre gratuite de Gemini, Google peut utiliser ce texte pour améliorer ses produits. C'est pourquoi l'application te le dit et te demande ton accord avant le premier envoi. Sans accord, rien n'est envoyé.",
          "Nous n'utilisons jamais tes PDF pour entraîner un modèle.",
        ],
      },
      {
        heading: "Le cache partagé",
        paragraphs: [
          "Si deux personnes importent exactement le même PDF et demandent le même type de résultat, le résultat déjà calculé est réutilisé au lieu de refaire un appel à l'IA. Cela économise les quotas gratuits.",
          "Ce résultat partagé ne contient ni ton identité ni tes modifications. Tes modifications, tes scores et tes cartes « sues » restent privés.",
        ],
      },
      {
        heading: "Où sont les fichiers",
        paragraphs: [
          "Les fichiers sont stockés sur Cloudflare R2 dans un espace privé : aucun lien public, chaque téléchargement passe par ton compte. Les emails (réinitialisation du mot de passe) sont envoyés par Brevo.",
        ],
      },
      {
        heading: "Durée de conservation",
        paragraphs: [
          "Tes données sont gardées tant que ton compte existe. Seul le dernier export PDF de chaque résumé est conservé.",
          "Quand tu supprimes un cours, un document ou ton compte, les données liées sont effacées. Un PDF identique importé par une autre personne n'est effacé que lorsque plus personne ne l'utilise.",
        ],
      },
      {
        heading: "Tes droits",
        paragraphs: [
          "Tu peux consulter, corriger et supprimer tes données. La suppression du compte se fait dans Paramètres. Pour toute autre demande : {contact}.",
          "Tu peux aussi saisir l'autorité de protection des données de ton pays (en Tunisie : l'INPDP).",
        ],
      },
      {
        heading: "Mineurs",
        paragraphs: [
          "Le service n'impose pas de condition d'âge. Si tu as moins de 18 ans, utilise-le avec l'accord de tes parents ou de ton tuteur.",
        ],
      },
      {
        heading: "Cookies",
        paragraphs: [
          "Un seul cookie est utilisé : celui de ta session, nécessaire pour rester connecté. Pas de publicité, pas de mesure d'audience, pas de revente de données.",
        ],
      },
    ],
  },
  terms: {
    title: "Conditions d'utilisation",
    sections: [
      {
        heading: "Le service",
        paragraphs: [
          "AI Study Assistant transforme tes cours PDF en résumés, schémas, cartes mentales, quiz et flashcards. Il est gratuit : pas d'abonnement, pas d'option payante.",
        ],
      },
      {
        heading: "Limites d'utilisation",
        paragraphs: [
          "Les ressources sont limitées : un nombre de générations par jour, une taille et un nombre de pages maximum par PDF. Les limites du jour sont affichées dans l'application. Elles peuvent changer selon les moyens disponibles.",
        ],
      },
      {
        heading: "Ce que tu importes",
        paragraphs: [
          "Importe seulement des documents que tu as le droit d'utiliser pour étudier. N'importe pas de données personnelles d'autres personnes.",
        ],
      },
      {
        heading: "L'IA peut se tromper",
        paragraphs: [
          "Les contenus sont produits par une IA. Les passages marqués « Du cours » renvoient à leur page : vérifie-les dans ton cours. Les « Compléments IA » ne viennent pas de ton document. Le service ne remplace ni ton cours ni tes enseignants.",
        ],
      },
      {
        heading: "Ton compte",
        paragraphs: [
          "Garde ton mot de passe pour toi. Un compte utilisé pour contourner les limites ou nuire au service peut être suspendu.",
          "Tu peux supprimer ton compte à tout moment dans Paramètres.",
        ],
      },
      {
        heading: "Disponibilité",
        paragraphs: [
          "Le service est fourni tel quel, sans garantie de disponibilité permanente. Il peut évoluer ou s'arrêter ; dans ce cas, tu seras prévenu pour récupérer tes contenus.",
        ],
      },
      {
        heading: "Droit applicable",
        paragraphs: ["Ces conditions relèvent du droit tunisien. Contact : {contact}."],
      },
    ],
  },
};

const en: LegalTexts = {
  updated: "Version of 18 December 2026",
  missing: "[to be completed by the operator before launch]",
  draft: "Text awaiting legal review.",
  links: { privacy: "Privacy policy", terms: "Terms of use" },
  consent: "By creating an account, you accept the {terms} and the {privacy}.",
  privacy: {
    title: "Privacy policy",
    sections: [
      {
        heading: "Who processes your data",
        paragraphs: [
          "AI Study Assistant is run by {operator}. For any question or request about your data: {contact}.",
        ],
      },
      {
        heading: "What we store",
        paragraphs: [
          "Your account: email address, first name if you give it, encrypted password (Argon2, never in clear text), languages and preferences.",
          "Your courses: the PDFs you import, the extracted text, and what is made from them (summaries, diagrams, mind maps, quizzes, flashcards, exports, your edits and your scores), as well as your questions to the AI tutor and its answers. You can clear a conversation at any time.",
          "Your answers to the flashcards: the date and the answer you chose, to work out your review schedule, and only yours. They are deleted with the course.",
          "How the service runs: generations per day, technical errors, IP address kept briefly to limit abuse.",
        ],
      },
      {
        heading: "The AI provider",
        paragraphs: [
          "To create a summary, a diagram or a quiz, the text of your course (and nothing else: not your email, not your name) is sent to Google Gemini, a service located outside Tunisia. For the AI tutor, it is your question and the closest passages of the course.",
          "On Gemini's free tier, Google may use this text to improve its products. That is why the app tells you and asks for your agreement before the first transfer. Without it, nothing is sent.",
          "We never use your PDFs to train a model.",
        ],
      },
      {
        heading: "The shared cache",
        paragraphs: [
          "If two people import exactly the same PDF and ask for the same kind of result, the result already computed is reused instead of calling the AI again. This saves the free quotas.",
          "This shared result contains neither your identity nor your edits. Your edits, scores and “known” cards stay private.",
        ],
      },
      {
        heading: "Where files are kept",
        paragraphs: [
          "Files are stored on Cloudflare R2 in a private space: no public link, every download goes through your account. Emails (password reset) are sent by Brevo.",
        ],
      },
      {
        heading: "How long we keep data",
        paragraphs: [
          "Your data is kept as long as your account exists. Only the latest PDF export of each summary is kept.",
          "When you delete a course, a document or your account, the related data is erased. An identical PDF imported by someone else is erased only when nobody uses it any more.",
        ],
      },
      {
        heading: "Your rights",
        paragraphs: [
          "You can access, correct and delete your data. Account deletion is in Settings. For any other request: {contact}.",
          "You can also contact the data protection authority of your country (in Tunisia: the INPDP).",
        ],
      },
      {
        heading: "Minors",
        paragraphs: [
          "The service has no age requirement. If you are under 18, use it with the agreement of your parents or guardian.",
        ],
      },
      {
        heading: "Cookies",
        paragraphs: [
          "Only one cookie is used: your session cookie, needed to stay signed in. No advertising, no audience tracking, no sale of data.",
        ],
      },
    ],
  },
  terms: {
    title: "Terms of use",
    sections: [
      {
        heading: "The service",
        paragraphs: [
          "AI Study Assistant turns your PDF courses into summaries, diagrams, mind maps, quizzes and flashcards. It is free: no subscription, no paid option.",
        ],
      },
      {
        heading: "Usage limits",
        paragraphs: [
          "Resources are limited: a number of generations per day, a maximum size and page count per PDF. Today's limits are shown in the app. They may change with the available means.",
        ],
      },
      {
        heading: "What you import",
        paragraphs: [
          "Only import documents you are allowed to use for studying. Do not import other people's personal data.",
        ],
      },
      {
        heading: "AI can be wrong",
        paragraphs: [
          "Content is produced by an AI. Passages marked “From the course” point to their page: check them in your course. “AI additions” do not come from your document. The service replaces neither your course nor your teachers.",
        ],
      },
      {
        heading: "Your account",
        paragraphs: [
          "Keep your password to yourself. An account used to get around the limits or harm the service may be suspended.",
          "You can delete your account at any time in Settings.",
        ],
      },
      {
        heading: "Availability",
        paragraphs: [
          "The service is provided as is, with no guarantee of permanent availability. It may change or stop; you will then be told in time to get your content back.",
        ],
      },
      {
        heading: "Governing law",
        paragraphs: ["These terms are governed by Tunisian law. Contact: {contact}."],
      },
    ],
  },
};

const ar: LegalTexts = {
  updated: "نسخة 18 ديسمبر 2026",
  missing: "[يُكمله المشغّل قبل الإطلاق]",
  draft: "نص في انتظار المراجعة القانونية.",
  links: { privacy: "سياسة الخصوصية", terms: "شروط الاستخدام" },
  consent: "بإنشاء حساب، أنت توافق على {terms} و{privacy}.",
  privacy: {
    title: "سياسة الخصوصية",
    sections: [
      {
        heading: "من يعالج بياناتك",
        paragraphs: [
          "يشغّل AI Study Assistant ‏{operator}. لأي سؤال أو طلب يخص بياناتك: {contact}.",
        ],
      },
      {
        heading: "ما نحفظه",
        paragraphs: [
          "حسابك: البريد الإلكتروني، الاسم إن أدخلته، كلمة المرور مشفّرة (Argon2، لا تُحفظ أبدًا كما هي)، اللغات والتفضيلات.",
          "دروسك: ملفات PDF التي تستوردها، النص المستخرج، وما يُنشأ منها (ملخصات، مخططات، خرائط ذهنية، اختبارات، بطاقات، ملفات مُصدَّرة، تعديلاتك ونتائجك)، وكذلك أسئلتك للمعلم الذكي وأجوبته. يمكنك مسح أي محادثة في أي وقت.",
          "إجاباتك على البطاقات: التاريخ والإجابة التي اخترتها، لحساب جدول مراجعتك أنت فقط. تُحذف مع الدرس.",
          "تشغيل الخدمة: عدد عمليات الإنشاء في اليوم، الأخطاء التقنية، عنوان IP يُحفظ لمدة قصيرة للحد من الإساءة.",
        ],
      },
      {
        heading: "مزوّد الذكاء الاصطناعي",
        paragraphs: [
          "لإنشاء ملخص أو مخطط أو اختبار، يُرسل نص درسك (ولا شيء غيره: لا بريدك ولا اسمك) إلى Google Gemini، وهي خدمة موجودة خارج تونس. أما للمعلم الذكي، فيُرسل سؤالك وأقرب مقاطع الدرس.",
          "في العرض المجاني لـ Gemini، قد تستخدم Google هذا النص لتحسين منتجاتها. لذلك يخبرك التطبيق ويطلب موافقتك قبل أول إرسال. دون موافقة، لا يُرسل شيء.",
          "لا نستخدم أبدًا ملفاتك لتدريب نموذج.",
        ],
      },
      {
        heading: "الذاكرة المشتركة",
        paragraphs: [
          "إذا استورد شخصان نفس ملف PDF تمامًا وطلبا نفس نوع النتيجة، تُعاد استخدام النتيجة المحسوبة مسبقًا بدل استدعاء الذكاء الاصطناعي من جديد. هذا يوفّر الحصص المجانية.",
          "لا تحتوي هذه النتيجة المشتركة على هويتك ولا على تعديلاتك. تبقى تعديلاتك ونتائجك وبطاقاتك المحفوظة خاصة.",
        ],
      },
      {
        heading: "أين تُحفظ الملفات",
        paragraphs: [
          "تُخزّن الملفات على Cloudflare R2 في مساحة خاصة: لا رابط عامًا، وكل تنزيل يمر عبر حسابك. تُرسل الرسائل (إعادة تعيين كلمة المرور) عبر Brevo.",
        ],
      },
      {
        heading: "مدة الحفظ",
        paragraphs: [
          "تُحفظ بياناتك ما دام حسابك موجودًا. لا يُحفظ إلا آخر ملف PDF مُصدَّر لكل ملخص.",
          "عند حذف درس أو مستند أو حسابك، تُمحى البيانات المرتبطة به. لا يُمحى ملف PDF مطابق استورده شخص آخر إلا عندما لا يستخدمه أحد.",
        ],
      },
      {
        heading: "حقوقك",
        paragraphs: [
          "يمكنك الاطلاع على بياناتك وتصحيحها وحذفها. حذف الحساب من الإعدادات. لأي طلب آخر: {contact}.",
          "يمكنك أيضًا التوجه إلى هيئة حماية المعطيات في بلدك (في تونس: الهيئة الوطنية لحماية المعطيات الشخصية).",
        ],
      },
      {
        heading: "القُصّر",
        paragraphs: [
          "لا تفرض الخدمة شرطًا للسن. إذا كان عمرك أقل من 18 سنة، استخدمها بموافقة والديك أو وليّك.",
        ],
      },
      {
        heading: "ملفات تعريف الارتباط",
        paragraphs: [
          "نستخدم ملفًا واحدًا فقط: ملف الجلسة، الضروري لبقائك متصلًا. لا إعلانات، لا قياس للزيارات، لا بيع للبيانات.",
        ],
      },
    ],
  },
  terms: {
    title: "شروط الاستخدام",
    sections: [
      {
        heading: "الخدمة",
        paragraphs: [
          "يحوّل AI Study Assistant دروسك بصيغة PDF إلى ملخصات ومخططات وخرائط ذهنية واختبارات وبطاقات. الخدمة مجانية: لا اشتراك ولا خيار مدفوع.",
        ],
      },
      {
        heading: "حدود الاستخدام",
        paragraphs: [
          "الموارد محدودة: عدد من عمليات الإنشاء في اليوم، وحجم وعدد صفحات أقصى لكل ملف. تظهر حدود اليوم في التطبيق، وقد تتغير حسب الإمكانيات المتاحة.",
        ],
      },
      {
        heading: "ما تستورده",
        paragraphs: [
          "استورد فقط مستندات يحق لك استخدامها للدراسة. لا تستورد بيانات شخصية لأشخاص آخرين.",
        ],
      },
      {
        heading: "قد يخطئ الذكاء الاصطناعي",
        paragraphs: [
          "المحتوى من إنتاج ذكاء اصطناعي. المقاطع الموسومة «من الدرس» تشير إلى صفحتها: تحقق منها في درسك. «الإضافات من الذكاء الاصطناعي» لا تأتي من مستندك. لا تعوّض الخدمة درسك ولا أساتذتك.",
        ],
      },
      {
        heading: "حسابك",
        paragraphs: [
          "احتفظ بكلمة مرورك لنفسك. قد يُعلّق الحساب المستخدم للتحايل على الحدود أو الإضرار بالخدمة.",
          "يمكنك حذف حسابك في أي وقت من الإعدادات.",
        ],
      },
      {
        heading: "التوفر",
        paragraphs: [
          "تُقدَّم الخدمة كما هي، دون ضمان توفر دائم. قد تتطور أو تتوقف؛ وعندها ستُبلَّغ في الوقت المناسب لاسترجاع محتواك.",
        ],
      },
      {
        heading: "القانون المطبق",
        paragraphs: ["تخضع هذه الشروط للقانون التونسي. للتواصل: {contact}."],
      },
    ],
  },
};

const es: LegalTexts = {
  updated: "Versión del 18 de diciembre de 2026",
  missing: "[a completar por el operador antes del lanzamiento]",
  draft: "Texto pendiente de revisión jurídica.",
  links: { privacy: "Política de privacidad", terms: "Condiciones de uso" },
  consent: "Al crear una cuenta, aceptas las {terms} y la {privacy}.",
  privacy: {
    title: "Política de privacidad",
    sections: [
      {
        heading: "Quién trata tus datos",
        paragraphs: [
          "AI Study Assistant está gestionado por {operator}. Para cualquier pregunta o solicitud sobre tus datos: {contact}.",
        ],
      },
      {
        heading: "Qué guardamos",
        paragraphs: [
          "Tu cuenta: correo, nombre si lo indicas, contraseña cifrada (Argon2, nunca en claro), idiomas y preferencias.",
          "Tus cursos: los PDF que importas, el texto extraído y lo que se crea a partir de ellos (resúmenes, esquemas, mapas mentales, tests, tarjetas, exportaciones, tus cambios y tus puntuaciones), así como tus preguntas al tutor IA y sus respuestas. Puedes borrar una conversación en cualquier momento.",
          "Tus respuestas a las tarjetas: la fecha y la respuesta elegida, para calcular tu calendario de repaso, y solo el tuyo. Se borran con el curso.",
          "El funcionamiento del servicio: generaciones por día, errores técnicos, dirección IP guardada poco tiempo para limitar abusos.",
        ],
      },
      {
        heading: "El proveedor de IA",
        paragraphs: [
          "Para crear un resumen, un esquema o un test, el texto de tu curso (y nada más: ni tu correo ni tu nombre) se envía a Google Gemini, un servicio situado fuera de Túnez. Para el tutor IA, se envían tu pregunta y los pasajes más cercanos del curso.",
          "En el plan gratuito de Gemini, Google puede usar este texto para mejorar sus productos. Por eso la app te lo indica y te pide tu acuerdo antes del primer envío. Sin acuerdo, no se envía nada.",
          "Nunca usamos tus PDF para entrenar un modelo.",
        ],
      },
      {
        heading: "La caché compartida",
        paragraphs: [
          "Si dos personas importan exactamente el mismo PDF y piden el mismo tipo de resultado, se reutiliza el resultado ya calculado en lugar de volver a llamar a la IA. Así se ahorran las cuotas gratuitas.",
          "Este resultado compartido no contiene tu identidad ni tus cambios. Tus cambios, puntuaciones y tarjetas «sabidas» siguen siendo privados.",
        ],
      },
      {
        heading: "Dónde están los archivos",
        paragraphs: [
          "Los archivos se guardan en Cloudflare R2 en un espacio privado: sin enlace público, cada descarga pasa por tu cuenta. Los correos (restablecer contraseña) se envían con Brevo.",
        ],
      },
      {
        heading: "Conservación",
        paragraphs: [
          "Tus datos se guardan mientras exista tu cuenta. Solo se conserva la última exportación PDF de cada resumen.",
          "Cuando borras un curso, un documento o tu cuenta, se eliminan los datos relacionados. Un PDF idéntico importado por otra persona solo se borra cuando ya nadie lo usa.",
        ],
      },
      {
        heading: "Tus derechos",
        paragraphs: [
          "Puedes consultar, corregir y eliminar tus datos. La eliminación de la cuenta está en Ajustes. Para cualquier otra solicitud: {contact}.",
          "También puedes acudir a la autoridad de protección de datos de tu país.",
        ],
      },
      {
        heading: "Menores",
        paragraphs: [
          "El servicio no exige una edad mínima. Si tienes menos de 18 años, úsalo con el acuerdo de tus padres o tutor.",
        ],
      },
      {
        heading: "Cookies",
        paragraphs: [
          "Solo se usa una cookie: la de tu sesión, necesaria para seguir conectado. Sin publicidad, sin medición de audiencia, sin venta de datos.",
        ],
      },
    ],
  },
  terms: {
    title: "Condiciones de uso",
    sections: [
      {
        heading: "El servicio",
        paragraphs: [
          "AI Study Assistant convierte tus cursos PDF en resúmenes, esquemas, mapas mentales, tests y tarjetas. Es gratuito: sin suscripción ni opción de pago.",
        ],
      },
      {
        heading: "Límites de uso",
        paragraphs: [
          "Los recursos son limitados: un número de generaciones por día y un tamaño y número de páginas máximo por PDF. Los límites del día se muestran en la app y pueden cambiar según los medios disponibles.",
        ],
      },
      {
        heading: "Lo que importas",
        paragraphs: [
          "Importa solo documentos que tengas derecho a usar para estudiar. No importes datos personales de otras personas.",
        ],
      },
      {
        heading: "La IA puede equivocarse",
        paragraphs: [
          "El contenido lo produce una IA. Los pasajes marcados «Del curso» remiten a su página: compruébalos en tu curso. Los «Complementos IA» no vienen de tu documento. El servicio no sustituye a tu curso ni a tus profesores.",
        ],
      },
      {
        heading: "Tu cuenta",
        paragraphs: [
          "Guarda tu contraseña para ti. Una cuenta usada para eludir los límites o dañar el servicio puede suspenderse.",
          "Puedes eliminar tu cuenta en cualquier momento en Ajustes.",
        ],
      },
      {
        heading: "Disponibilidad",
        paragraphs: [
          "El servicio se ofrece tal cual, sin garantía de disponibilidad permanente. Puede cambiar o cerrar; en ese caso se te avisará a tiempo para recuperar tu contenido.",
        ],
      },
      {
        heading: "Ley aplicable",
        paragraphs: ["Estas condiciones se rigen por la ley tunecina. Contacto: {contact}."],
      },
    ],
  },
};

const de: LegalTexts = {
  updated: "Fassung vom 18. Dezember 2026",
  missing: "[vom Betreiber vor dem Start zu ergänzen]",
  draft: "Text wartet auf rechtliche Prüfung.",
  links: { privacy: "Datenschutzerklärung", terms: "Nutzungsbedingungen" },
  consent: "Mit der Kontoerstellung akzeptierst du die {terms} und die {privacy}.",
  privacy: {
    title: "Datenschutzerklärung",
    sections: [
      {
        heading: "Wer deine Daten verarbeitet",
        paragraphs: [
          "AI Study Assistant wird betrieben von {operator}. Für Fragen oder Anträge zu deinen Daten: {contact}.",
        ],
      },
      {
        heading: "Was wir speichern",
        paragraphs: [
          "Dein Konto: E-Mail-Adresse, Vorname falls angegeben, verschlüsseltes Passwort (Argon2, nie im Klartext), Sprachen und Einstellungen.",
          "Deine Kurse: die importierten PDFs, der extrahierte Text und was daraus entsteht (Zusammenfassungen, Schaubilder, Mindmaps, Quiz, Lernkarten, Exporte, deine Änderungen und Ergebnisse) sowie deine Fragen an den KI-Tutor und seine Antworten. Du kannst eine Unterhaltung jederzeit löschen.",
          "Deine Antworten auf die Lernkarten: Datum und gewählte Antwort, um deinen Wiederholungsplan zu berechnen, und nur deinen. Sie werden mit dem Kurs gelöscht.",
          "Der Betrieb: Erstellungen pro Tag, technische Fehler, IP-Adresse kurzzeitig zur Missbrauchsabwehr.",
        ],
      },
      {
        heading: "Der KI-Anbieter",
        paragraphs: [
          "Für eine Zusammenfassung, ein Schaubild oder ein Quiz wird der Text deines Kurses (sonst nichts: weder E-Mail noch Name) an Google Gemini gesendet, einen Dienst außerhalb Tunesiens. Beim KI-Tutor sind es deine Frage und die passendsten Kursstellen.",
          "Im kostenlosen Gemini-Tarif darf Google diesen Text zur Verbesserung seiner Produkte nutzen. Deshalb weist die App darauf hin und fragt vor der ersten Übermittlung nach deiner Zustimmung. Ohne Zustimmung wird nichts gesendet.",
          "Wir nutzen deine PDFs nie zum Trainieren eines Modells.",
        ],
      },
      {
        heading: "Der gemeinsame Cache",
        paragraphs: [
          "Importieren zwei Personen genau dasselbe PDF und fordern dieselbe Art von Ergebnis an, wird das bereits berechnete Ergebnis wiederverwendet, statt die KI erneut aufzurufen. Das spart die kostenlosen Kontingente.",
          "Dieses gemeinsame Ergebnis enthält weder deine Identität noch deine Änderungen. Deine Änderungen, Ergebnisse und „gewussten“ Karten bleiben privat.",
        ],
      },
      {
        heading: "Wo die Dateien liegen",
        paragraphs: [
          "Dateien liegen bei Cloudflare R2 in einem privaten Bereich: kein öffentlicher Link, jeder Download läuft über dein Konto. E-Mails (Passwort zurücksetzen) werden über Brevo versendet.",
        ],
      },
      {
        heading: "Speicherdauer",
        paragraphs: [
          "Deine Daten bleiben gespeichert, solange dein Konto besteht. Nur der letzte PDF-Export jeder Zusammenfassung wird aufbewahrt.",
          "Löschst du einen Kurs, ein Dokument oder dein Konto, werden die zugehörigen Daten gelöscht. Ein identisches PDF einer anderen Person wird erst gelöscht, wenn es niemand mehr nutzt.",
        ],
      },
      {
        heading: "Deine Rechte",
        paragraphs: [
          "Du kannst deine Daten einsehen, berichtigen und löschen. Das Konto löschst du in den Einstellungen. Für andere Anliegen: {contact}.",
          "Du kannst dich auch an die Datenschutzbehörde deines Landes wenden.",
        ],
      },
      {
        heading: "Minderjährige",
        paragraphs: [
          "Der Dienst setzt kein Mindestalter voraus. Bist du unter 18, nutze ihn mit Zustimmung deiner Eltern oder deines Vormunds.",
        ],
      },
      {
        heading: "Cookies",
        paragraphs: [
          "Es wird nur ein Cookie verwendet: dein Sitzungs-Cookie, nötig, um angemeldet zu bleiben. Keine Werbung, keine Reichweitenmessung, kein Datenverkauf.",
        ],
      },
    ],
  },
  terms: {
    title: "Nutzungsbedingungen",
    sections: [
      {
        heading: "Der Dienst",
        paragraphs: [
          "AI Study Assistant macht aus deinen PDF-Kursen Zusammenfassungen, Schaubilder, Mindmaps, Quiz und Lernkarten. Er ist kostenlos: kein Abo, keine kostenpflichtige Option.",
        ],
      },
      {
        heading: "Nutzungsgrenzen",
        paragraphs: [
          "Die Ressourcen sind begrenzt: eine Anzahl Erstellungen pro Tag, eine Höchstgröße und Seitenzahl pro PDF. Die Tagesgrenzen stehen in der App und können sich je nach verfügbaren Mitteln ändern.",
        ],
      },
      {
        heading: "Was du importierst",
        paragraphs: [
          "Importiere nur Dokumente, die du zum Lernen nutzen darfst. Importiere keine personenbezogenen Daten anderer.",
        ],
      },
      {
        heading: "KI kann sich irren",
        paragraphs: [
          "Die Inhalte erzeugt eine KI. Als „Aus dem Kurs“ markierte Stellen verweisen auf ihre Seite: prüfe sie in deinem Kurs. „KI-Ergänzungen“ stammen nicht aus deinem Dokument. Der Dienst ersetzt weder deinen Kurs noch deine Lehrkräfte.",
        ],
      },
      {
        heading: "Dein Konto",
        paragraphs: [
          "Behalte dein Passwort für dich. Ein Konto, das Grenzen umgeht oder dem Dienst schadet, kann gesperrt werden.",
          "Du kannst dein Konto jederzeit in den Einstellungen löschen.",
        ],
      },
      {
        heading: "Verfügbarkeit",
        paragraphs: [
          "Der Dienst wird ohne Gewähr dauerhafter Verfügbarkeit bereitgestellt. Er kann sich ändern oder eingestellt werden; dann wirst du rechtzeitig informiert, um deine Inhalte zu sichern.",
        ],
      },
      {
        heading: "Anwendbares Recht",
        paragraphs: ["Es gilt tunesisches Recht. Kontakt: {contact}."],
      },
    ],
  },
};

const it: LegalTexts = {
  updated: "Versione del 18 dicembre 2026",
  missing: "[da completare a cura del gestore prima del lancio]",
  draft: "Testo in attesa di revisione legale.",
  links: { privacy: "Informativa sulla privacy", terms: "Condizioni d'uso" },
  consent: "Creando un account accetti le {terms} e l'{privacy}.",
  privacy: {
    title: "Informativa sulla privacy",
    sections: [
      {
        heading: "Chi tratta i tuoi dati",
        paragraphs: [
          "AI Study Assistant è gestito da {operator}. Per domande o richieste sui tuoi dati: {contact}.",
        ],
      },
      {
        heading: "Cosa conserviamo",
        paragraphs: [
          "Il tuo account: email, nome se lo indichi, password cifrata (Argon2, mai in chiaro), lingue e preferenze.",
          "I tuoi corsi: i PDF che importi, il testo estratto e ciò che ne deriva (riassunti, schemi, mappe mentali, quiz, flashcard, esportazioni, le tue modifiche e i tuoi punteggi), oltre alle tue domande al tutor IA e alle sue risposte. Puoi cancellare una conversazione in qualsiasi momento.",
          "Le tue risposte alle flashcard: la data e la risposta scelta, per calcolare il tuo calendario di ripasso, e solo il tuo. Vengono cancellate insieme al corso.",
          "Il funzionamento del servizio: generazioni al giorno, errori tecnici, indirizzo IP conservato per poco tempo per limitare gli abusi.",
        ],
      },
      {
        heading: "Il fornitore di IA",
        paragraphs: [
          "Per creare un riassunto, uno schema o un quiz, il testo del tuo corso (e nient'altro: né email né nome) viene inviato a Google Gemini, un servizio situato fuori dalla Tunisia. Per il tutor IA, vengono inviati la tua domanda e i passaggi più vicini del corso.",
          "Nel piano gratuito di Gemini, Google può usare questo testo per migliorare i suoi prodotti. Per questo l'app te lo dice e chiede il tuo consenso prima del primo invio. Senza consenso non viene inviato nulla.",
          "Non usiamo mai i tuoi PDF per addestrare un modello.",
        ],
      },
      {
        heading: "La cache condivisa",
        paragraphs: [
          "Se due persone importano esattamente lo stesso PDF e chiedono lo stesso tipo di risultato, il risultato già calcolato viene riutilizzato invece di richiamare l'IA. Così si risparmiano le quote gratuite.",
          "Questo risultato condiviso non contiene la tua identità né le tue modifiche. Modifiche, punteggi e carte «sapute» restano privati.",
        ],
      },
      {
        heading: "Dove sono i file",
        paragraphs: [
          "I file sono conservati su Cloudflare R2 in uno spazio privato: nessun link pubblico, ogni download passa dal tuo account. Le email (reimpostazione della password) sono inviate tramite Brevo.",
        ],
      },
      {
        heading: "Conservazione",
        paragraphs: [
          "I tuoi dati sono conservati finché esiste il tuo account. Si conserva solo l'ultima esportazione PDF di ogni riassunto.",
          "Quando elimini un corso, un documento o l'account, i dati collegati vengono cancellati. Un PDF identico importato da un'altra persona viene cancellato solo quando nessuno lo usa più.",
        ],
      },
      {
        heading: "I tuoi diritti",
        paragraphs: [
          "Puoi consultare, correggere e cancellare i tuoi dati. L'eliminazione dell'account è in Impostazioni. Per altre richieste: {contact}.",
          "Puoi anche rivolgerti all'autorità per la protezione dei dati del tuo paese.",
        ],
      },
      {
        heading: "Minori",
        paragraphs: [
          "Il servizio non impone limiti di età. Se hai meno di 18 anni, usalo con il consenso dei genitori o del tutore.",
        ],
      },
      {
        heading: "Cookie",
        paragraphs: [
          "Si usa un solo cookie: quello di sessione, necessario per restare connesso. Niente pubblicità, niente misurazione del pubblico, nessuna vendita di dati.",
        ],
      },
    ],
  },
  terms: {
    title: "Condizioni d'uso",
    sections: [
      {
        heading: "Il servizio",
        paragraphs: [
          "AI Study Assistant trasforma i tuoi corsi PDF in riassunti, schemi, mappe mentali, quiz e flashcard. È gratuito: nessun abbonamento, nessuna opzione a pagamento.",
        ],
      },
      {
        heading: "Limiti di utilizzo",
        paragraphs: [
          "Le risorse sono limitate: un numero di generazioni al giorno, una dimensione e un numero di pagine massimi per PDF. I limiti del giorno sono indicati nell'app e possono cambiare in base ai mezzi disponibili.",
        ],
      },
      {
        heading: "Cosa importi",
        paragraphs: [
          "Importa solo documenti che hai il diritto di usare per studiare. Non importare dati personali di altre persone.",
        ],
      },
      {
        heading: "L'IA può sbagliare",
        paragraphs: [
          "I contenuti sono prodotti da un'IA. I passaggi segnati «Dal corso» rimandano alla loro pagina: verificali nel tuo corso. Le «Integrazioni IA» non vengono dal tuo documento. Il servizio non sostituisce il tuo corso né i tuoi insegnanti.",
        ],
      },
      {
        heading: "Il tuo account",
        paragraphs: [
          "Tieni per te la password. Un account usato per aggirare i limiti o danneggiare il servizio può essere sospeso.",
          "Puoi eliminare l'account in qualsiasi momento in Impostazioni.",
        ],
      },
      {
        heading: "Disponibilità",
        paragraphs: [
          "Il servizio è fornito così com'è, senza garanzia di disponibilità permanente. Può cambiare o chiudere; in tal caso sarai avvisato in tempo per recuperare i tuoi contenuti.",
        ],
      },
      {
        heading: "Legge applicabile",
        paragraphs: ["Queste condizioni sono regolate dalla legge tunisina. Contatto: {contact}."],
      },
    ],
  },
};

export const LEGAL: Record<LanguageCode, LegalTexts> = { fr, en, ar, es, de, it };
