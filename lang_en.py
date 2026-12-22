"""English text for the game. Keys are the Hebrew strings exactly as they appear in main.py.
TEMPLATES: f-strings, with '{}' for each slot (in English use '{}' in the same order, or '{0}', '{1}' to reorder).
"""

EXACT = {
    # ---------------------------------------------------------------- bites / food
    "לא ארסי": "non-venomous",
    "חונק, לא ארסי": "constrictor, non-venomous",
    "ארס חלש": "weak venom",
    "ארס דם ורקמות": "blood & tissue venom",
    "ארס עצבי": "nerve venom",
    "מכרסמים": "rodents",
    "צפרדעים": "frogs",
    "נחשים אחרים": "other snakes",

    # ---------------------------------------------------------------- species: Asia
    "זעמן שחור": "Black Whip Snake",
    "עד כ-2.5 מ'": "up to about 2.5 m",
    "מכרסמים, לטאות וציפורים": "rodents, lizards and birds",
    "מהנחשים הגדולים והמהירים בישראל. לא ארסי, אבל נושך בעוצמה כשתופסים אותו.":
        "One of the biggest and fastest snakes in Israel. Not venomous, but it bites hard when caught.",
    "חנק מצוי": "Javelin Sand Boa",
    'עד 80 ס"מ': "up to 80 cm",
    "מכרסמים ולטאות": "rodents and lizards",
    "חי קבור בחול ותופס טרף מהמארב, ואז חונק אותו בליפופים.":
        "Lives buried in the sand, ambushes its prey and then squeezes it in its coils.",
    "נחש חולות": "Schokari Sand Racer",
    "עד 1.2 מ'": "up to 1.2 m",
    "לטאות, מכרסמים קטנים וציפורים": "lizards, small rodents and birds",
    "מהנחשים המהירים במדבר. שיני הארס שלו נמצאות בחלק האחורי של הפה.":
        "One of the fastest snakes in the desert. Its venom fangs are at the back of its mouth.",
    "עכן קטן": "Sahara Sand Viper",
    'עד 35 ס"מ': "up to 35 cm",
    "לטאות ומכרסמים קטנים": "lizards and small rodents",
    "קובר את עצמו בחול כך שרק העיניים בחוץ, וזז בתנועה צידית על החול.":
        "Buries itself in the sand with only its eyes showing, and moves sideways across the sand.",
    "עכן גדול": "Arabian Horned Viper",
    'עד 85 ס"מ': "up to 85 cm",
    "צפע חולות של חצי האי ערב והנגב. פעיל בעיקר בלילה.":
        "A sand viper of Arabia and the Negev. Active mostly at night.",
    "צפע ארץ-ישראלי": "Palestine Viper",
    "עד 1.3 מ'": "up to 1.3 m",
    "מכרסמים וציפורים": "rodents and birds",
    "אחראי לרוב הכשות הנחשים בישראל - ויש נגדו נסיוב שמיוצר בארץ.":
        "Responsible for most snakebites in Israel - and there's an antivenom for it made in the country.",
    "עכן חרטומים": "Desert Horned Viper",
    "לטאות, מכרסמים וציפורים": "lizards, rodents and birds",
    "על כל עין יש לו קשקש מחודד שנראה כמו קרן קטנה.": "Above each eye it has a pointed scale that looks like a little horn.",
    "פתן שחור": "Black Desert Cobra",
    "לטאות, ציפורים ומכרסמים": "lizards, birds and rodents",
    "קרוב משפחה של הקוברות. ארס עצבי חזק, פעיל בעיקר בלילה.":
        "A relative of the cobras. Strong nerve venom, active mostly at night.",
    "שרף עין גדי": "Israeli Mole Viper",
    "לטאות ומכרסמים במחילות": "lizards and rodents in burrows",
    "מכיש הצידה בלי לפתוח את הפה - לכן אסור להחזיק אותו מאחורי הראש.":
        "Strikes sideways without opening its mouth - so you must never hold it behind the head.",

    # ---------------------------------------------------------------- species: Africa
    "פיתון מלכותי": "Ball Python",
    "עד 1.5 מ'": "up to 1.5 m",
    "כשהוא מפחד הוא מתגלגל לכדור ומחביא את הראש באמצע.": "When scared it rolls into a ball and hides its head in the middle.",
    "נחש שיחים ירוק": "Green Bush Snake",
    "עד 1 מ'": "up to 1 m",
    "צפרדעים ולטאות": "frogs and lizards",
    "לא מזיק - אבל אנשים מבלבלים אותו עם הממבה הירוקה.": "Harmless - but people mistake it for the green mamba.",
    "בומסלנג": "Boomslang",
    "עד 1.8 מ'": "up to 1.8 m",
    "זיקיות, ציפורים וצפרדעים": "chameleons, birds and frogs",
    "הארס שלו פועל לאט: תסמינים יכולים להופיע רק אחרי שעות.": "Its venom works slowly: symptoms can appear only hours later.",
    "צפע שיחים": "Bush Viper",
    'עד 75 ס"מ': "up to 75 cm",
    "צפרדעים, מכרסמים ולטאות": "frogs, rodents and lizards",
    "חי על שיחים ועצים ונאחז בענפים בעזרת הזנב.": "Lives in bushes and trees and grips branches with its tail.",
    "פתן גבוני": "Gaboon Viper",
    'יש לו את שיני הארס הארוכות ביותר מכל הנחשים - עד 5 ס"מ.': "It has the longest venom fangs of any snake - up to 5 cm.",
    "קוברת יער": "Forest Cobra",
    "עד 2.7 מ'": "up to 2.7 m",
    "דגים, צפרדעים, מכרסמים ונחשים": "fish, frogs, rodents and snakes",
    "מהקוברות הגדולות באפריקה, ושחיינית מצוינת.": "One of the largest cobras in Africa, and an excellent swimmer.",
    "ממבה ירוקה": "Western Green Mamba",
    "עד 2 מ'": "up to 2 m",
    "ציפורים ומכרסמים": "birds and rodents",
    "חיה כמעט כל הזמן על עצים. ארס עצבי מהיר.": "Lives almost entirely in trees. Fast-acting nerve venom.",
    "צפע קרנף": "Rhinoceros Viper",
    "מכרסמים, צפרדעים ודגים": "rodents, frogs and fish",
    "קרניים על האף וצבעים עזים שדווקא מסווים אותו על רצפת היער.":
        "Horns on its nose and bold colours that actually camouflage it on the forest floor.",
    "נחש גפן": "Twig Snake",
    "עד 1.4 מ'": "up to 1.4 m",
    "לטאות, צפרדעים וציפורים": "lizards, frogs and birds",
    "לאישונים שלו צורה של חור מנעול אופקי, והוא נראה בדיוק כמו ענף.":
        "Its pupils are shaped like a sideways keyhole, and it looks exactly like a twig.",

    # ---------------------------------------------------------------- species: Europe
    "נחש המים": "Grass Snake",
    "צפרדעים, קרפדות ודגים": "frogs, toads and fish",
    "כשמאיימים עליו הוא מעמיד פני מת - הופך על הגב ופותח את הפה.":
        "When threatened it plays dead - rolls onto its back and opens its mouth.",
    "זעמן חלקלק": "Smooth Snake",
    'עד 70 ס"מ': "up to 70 cm",
    "חונק את הטרף שלו בליפופים, למרות שהוא נחש קטן.": "Squeezes its prey in its coils, even though it's a small snake.",
    "נחש שוט ירוק": "Green Whip Snake",
    "מהיר מאוד ונושך כשתופסים אותו, אבל לא מסוכן לאדם.": "Very fast and bites when caught, but not dangerous to people.",
    "נחש אסקולפיוס": "Aesculapian Snake",
    "מטפס מצוין על עצים. הנחש שעל מטה אסקלפיוס - סמל הרפואה.":
        "An excellent tree climber. The snake on the Rod of Asclepius - the symbol of medicine.",
    "צפע מצוי": "Common Adder",
    'עד 65 ס"מ': "up to 65 cm",
    "מכרסמים, לטאות וצפרדעים": "rodents, lizards and frogs",
    "הנחש שחי הכי צפונה בעולם - אפילו מעבר לחוג הקוטב.": "The snake that lives farthest north in the world - even beyond the Arctic Circle.",
    "צפע אספ": "Asp Viper",
    "קצה האף שלו מעט מורם כלפי מעלה.": "The tip of its nose is slightly turned up.",
    "נחש נמרי": "Leopard Snake",
    "נחשב לאחד הנחשים היפים באירופה, עם כתמים אדומים כמו של נמר.":
        "Considered one of Europe's most beautiful snakes, with red spots like a leopard's.",
    "צפע קרני": "Nose-horned Viper",
    'עד 95 ס"מ': "up to 95 cm",
    "קרן רכה על קצה האף. נחשב לאחד הנחשים המסוכנים באירופה.":
        "A soft horn on the tip of its nose. Considered one of the most dangerous snakes in Europe.",

    # ---------------------------------------------------------------- species: America
    "נחש מלך": "California Kingsnake",
    "נחשים אחרים, מכרסמים ולטאות": "other snakes, rodents and lizards",
    "אוכל נחשים - גם עכסנים - ומחוסן במידה רבה לארס שלהם.": "Eats snakes - rattlesnakes too - and is largely immune to their venom.",
    "נחש גופר": "Gopher Snake",
    "מכרסמים, ציפורים וביצים": "rodents, birds and eggs",
    "מחקה עכסן: לוחש בקול ומנער את הזנב כדי להפחיד.": "Imitates a rattlesnake: hisses loudly and shakes its tail to scare you off.",
    "נחש מבריק": "Glossy Snake",
    "לטאות ומכרסמים": "lizards and rodents",
    "הקשקשים החלקים שלו נותנים לו ברק מיוחד. פעיל בלילה.": "Its smooth scales give it a special shine. Active at night.",
    "נחש לילה": "Night Snake",
    'עד 50 ס"מ': "up to 50 cm",
    "לטאות, צפרדעים וביצים של זוחלים": "lizards, frogs and reptile eggs",
    "קטן ופעיל בלילה. ארס חלש מאוד שלא מסוכן לאדם.": "Small and active at night. Very weak venom that isn't dangerous to people.",
    "נחש אף-את": "Shovel-nosed Snake",
    'עד 40 ס"מ': "up to 40 cm",
    "חרקים, עקרבים ועכבישים": "insects, scorpions and spiders",
    "שוחה בתוך החול בעזרת האף השטוח שלו, כמו את חפירה.": "Swims through the sand with its flat nose, like a shovel.",
    "בואה ורודה": "Rosy Boa",
    "עד 1.1 מ'": "up to 1.1 m",
    "מכרסמים וציפורים קטנות": "rodents and small birds",
    "מהבואות היחידות בארצות הברית. איטי ורגוע מאוד.": "One of the only boas in the United States. Slow and very calm.",
    "עכסן קרני": "Sidewinder",
    "זז בתנועה צידית על החול ומשאיר סימנים בצורת J.": "Moves sideways across the sand and leaves J-shaped tracks.",
    "עכסן יהלומי": "Western Diamondback Rattlesnake",
    "הרעשן בזנב מקבל טבעת חדשה בכל פעם שהנחש משיל את עורו.": "The rattle on its tail gets a new ring every time the snake sheds its skin.",
    "עכסן מוהבי": "Mojave Rattlesnake",
    "בארס שלו יש רעלן עצבי - מהעכסנים המסוכנים ביותר.": "Its venom contains a nerve toxin - one of the most dangerous rattlesnakes.",
    "נחש אלמוגים": "Sonoran Coral Snake",
    'עד 55 ס"מ': "up to 55 cm",
    "נחשים עיוורים ונחשים קטנים": "blind snakes and small snakes",
    "ארס עצבי חזק, אבל הוא ביישן ונושך רק לעיתים נדירות.": "Strong nerve venom, but it's shy and rarely bites.",
    "עכסן סנטה קטלינה": "Santa Catalina Rattlesnake",
    "חי רק באי אחד במפרץ קליפורניה ואיבד את הרעשן - בסכנת הכחדה חמורה.":
        "Lives on just one island in the Gulf of California and has lost its rattle - critically endangered.",

    # ---------------------------------------------------------------- guide: danger / feeding
    "לא ארסי. הנשיכה כואבת אבל לא מסוכנת - שוטפים ומחטאים את הפצע.":
        "Non-venomous. The bite hurts but isn't dangerous - wash and disinfect the wound.",
    "לא ארסי. חונק את הטרף בליפופים. אם נכרך על היד - פורמים אותו בעדינות מהזנב.":
        "Non-venomous. Squeezes its prey in its coils. If it wraps around your arm - gently unwind it from the tail.",
    "ארס חלש מהשיניים האחוריות. גורם לנפיחות מקומית שחולפת לבד.":
        "Weak venom from the back fangs. Causes local swelling that goes away by itself.",
    "ארס דם ורקמות: כאב חזק, נפיחות ודימום. צריך נסיוב - ומהר לבית חולים.":
        "Blood & tissue venom: strong pain, swelling and bleeding. Needs antivenom - and a fast trip to hospital.",
    "ארס עצבי: פוגע בשרירים ובנשימה. מצב חירום - נסיוב מיד!":
        "Nerve venom: affects the muscles and breathing. An emergency - antivenom right away!",
    "בטרריום: עכבר או גרביל קטן פעם בשבוע-שבועיים, תמיד עם פינצטה ארוכה.":
        "In a terrarium: a small mouse or gerbil every week or two, always with long tweezers.",
    "בטרריום: צפרדעים או דגים קטנים פעמיים בשבוע, ליד כלי מים גדול.":
        "In a terrarium: frogs or small fish twice a week, next to a big water bowl.",
    "בטרריום: אוכל נחשים אחרים! מגדלים אותו לבד בטרריום, בלי שותפים.":
        "In a terrarium: it eats other snakes! Keep it alone, with no tank mates.",

    # ---------------------------------------------------------------- people / ranks
    "פרופסור אלונה": "Professor Alona",
    "החבר": "Your friend",
    "אתם": "You",
    "חוקרים מתחילים": "Beginner Researcher",
    "חוקרי שטח": "Field Researcher",
    "מומחי זוחלים": "Reptile Expert",
    "זואולוגים בכירים": "Senior Zoologist",
    "הזואולוגים המצליחים בעולם": "The World's Greatest Zoologist",

    # ---------------------------------------------------------------- story: chapter 1
    "הלילה הראשון במדבר": "The First Night in the Desert",
    "שלום {name}! אני פרופסור אלונה, חוקרת זוחלים. שמעתי שאתם רוצים להיות זואולוגים?":
        "Hello {name}! I'm Professor Alona, a reptile researcher. I hear you want to become a zoologist?",
    "כן! נחשים זה הדבר הכי מעניין בעולם!": "Yes! Snakes are the most interesting thing in the world!",
    "מצוין. כדי לקבל את התואר 'זואולוג מצליח' תצאו לארבע משלחות: אסיה, אפריקה, אירופה ואמריקה.":
        "Excellent. To earn the title 'Successful Zoologist' you'll go on four expeditions: Asia, Africa, Europe and America.",
    "קודם כל - ציוד. נעלי טיולים גבוהות, שק לנחשים ומקל נחשים. בלעדיהם לא יוצאים לשטח!":
        "First things first - gear. High hiking boots, a snake bag and a snake hook. Never go into the field without them!",
    "קחו גם את ספר זיהוי הנחשים, ואם אפשר - נסיוב וערכת עזרה ראשונה. אני אהיה איתכם בקשר בטלפון.":
        "Take the snake field guide too, and if you can - antivenom and a first-aid kit. I'll keep in touch by phone.",
    "לאסוף נעליים, שק ומקל נחשים": "Pick up the boots, bag and snake hook",
    "מצוין! עם המקל מצמידים את ראש הנחש לקרקע - כך הוא לא יכול להכיש.":
        "Great! With the hook you pin the snake's head to the ground - that way it can't bite.",
    "לקחת את ספר זיהוי הנחשים": "Take the snake field guide",
    "בספר יש תמונה ומידע על כל נחש. בשטח לוחצים B כדי לפתוח אותו.":
        "The book has a picture and facts for every snake. In the field, press B to open it.",
    "בונוס: לקחת נסיוב וערכת עזרה ראשונה": "Bonus: take the antivenom and first-aid kit",
    "חכם מאוד. V לנסיוב אחרי הכשה ארסית, F לחבישה.": "Very wise. V for antivenom after a venomous bite, F for bandages.",
    "לצאת לאוטו (הדלת למטה)": "Go out to the car (the door at the bottom)",
    "הגעתם למדבר! נחשי מדבר יוצאים בלילה, כשקריר. חכו ליד האוטו עד שיחשיך.":
        "You've reached the desert! Desert snakes come out at night, when it's cool. Wait by the car until dark.",
    "בינתיים הסתכלו מסביב: סלעים, שיחים ועקבות בחול - שם הנחשים מתחבאים ביום.":
        "Meanwhile, look around: rocks, bushes and tracks in the sand - that's where snakes hide by day.",
    "הלילה ירד! הפנס פונה לאן שאתם מסתכלים - העכבר מכוון אותו.":
        "Night has fallen! The flashlight points where you look - aim it with the mouse.",
    "רוב הנחשים כאן לא ארסיים. התחילו עם נחש לא ארסי - ותמיד בדקו בספר מי עומד מולכם.":
        "Most snakes here aren't venomous. Start with a harmless one - and always check the book to see who you're facing.",
    "לחכות ללילה": "Wait for night",
    "לתפוס נחש לא ארסי": "Catch a non-venomous snake",
    "יפה מאוד {name} - הנחש הראשון שלכם! עכשיו נחש ארסי: כשהוא מנסה להכיש - רווח מהר!":
        "Very nice, {name} - your first snake! Now a venomous one: when it tries to bite - Space, fast!",
    "להצמיד ראש של נחש ארסי (רווח)": "Pin the head of a venomous snake (Space)",
    "בדיוק ככה! הצמדה עם המקל היא הדבר הכי חשוב שזואולוג לומד.":
        "Exactly like that! Pinning with the hook is the most important thing a zoologist learns.",
    "לפתוח את הספר בשטח (B)": "Open the book in the field (B)",
    "תמיד בודקים בספר: כמה הנחש מסוכן ומה הוא אוכל.": "Always check the book: how dangerous the snake is and what it eats.",
    "לתפוס מכרסם - אוכל לנחש בבית": "Catch a rodent - food for a snake at home",
    "מכרסם בשק! בבית תוכלו להאכיל בו נחש בטרריום.": "A rodent in the bag! At home you can feed it to a snake in the terrarium.",
    "לצבור 100 נקודות": "Earn 100 points",
    "בונוס: לתפוס נחש של 10 נקודות": "Bonus: catch a 10-point snake",
    "נחש נדיר! זה בדיוק מה שזואולוגים מחפשים.": "A rare snake! That's exactly what zoologists look for.",
    "עבודה מצוינת! קיבלתי דיווח על מערה בקצה המדבר... משהו גדול מתחבא שם.":
        "Excellent work! I got a report about a cave at the edge of the desert... something big is hiding there.",
    "זו אמא הנחשה הגדולה. רווח = מכה עם המקל. כשהיא רועדת - זוזו, היא עומדת לקפוץ!":
        "It's the Big Mother Snake. Space = hit with the hook. When she shakes - move, she's about to lunge!",
    "{name}, ניצחתם את אמא הנחשה הגדולה! המשלחת הראשונה הושלמה.":
        "{name}, you beat the Big Mother Snake! The first expedition is complete.",
    "מהיום אתם 'חוקרי שטח'. נתראה בבית - הבא בתור: יער הגשם באפריקה!":
        "From today you're a 'Field Researcher'. See you at home - next up: the African rainforest!",

    # ---------------------------------------------------------------- story: chapter 2
    "נחשים מעל הראש": "Snakes Overhead",
    "ברוכים השבים, {name}! אם תפסתם נחש - שימו אותו בטרריום ליד החלון ונסו להאכיל אותו.":
        "Welcome back, {name}! If you caught a snake - put it in the terrarium by the window and try to feed it.",
    "המשלחת הבאה: יער הגשם באפריקה. שם הנחשים חיים גם למעלה, על העצים.":
        "Next expedition: the African rainforest. There, snakes also live up high, in the trees.",
    "בונוס: להאכיל נחש בטרריום": "Bonus: feed a snake in the terrarium",
    "הנחש שלכם שבע ומרוצה. זואולוג טוב יודע מה כל נחש אוכל.": "Your snake is full and happy. A good zoologist knows what every snake eats.",
    "לצאת לאוטו": "Go out to the car",
    "יער הגשם! הסתכלו למעלה: זנב שמשתלשל מבין העלים אומר שנחש מחכה שם.":
        "The rainforest! Look up: a tail dangling from the leaves means a snake is waiting there.",
    "אם נחש קופץ עליכם מעץ - אל תיבהלו. רווח, והוא מוצמד.": "If a snake drops on you from a tree - don't panic. Space, and it's pinned.",
    "לילה ביער. שומעים את הצפרדעים? איפה שיש צפרדעים - יש גם מי שאוכל אותן.":
        "Night in the forest. Hear the frogs? Where there are frogs - there's someone who eats them.",
    "לשרוד נחש שקופץ מעץ (רווח)": "Survive a snake dropping from a tree (Space)",
    "תגובה מהירה! ככה שורדים ביער.": "Quick reflexes! That's how you survive in the forest.",
    "לתפוס צפרדע": "Catch a frog",
    "צפרדע! יש נחשים שאוכלים בעיקר צפרדעים - בדקו בספר.": "A frog! Some snakes eat mostly frogs - check the book.",
    "לתפוס נחש עצים": "Catch a tree snake",
    "נחש עצים בשק - כל הכבוד!": "A tree snake in the bag - well done!",
    "בונוס: לתפוס ממבה ירוקה": "Bonus: catch a green mamba",
    "ממבה ירוקה! אחד הנחשים המרשימים באפריקה.": "A green mamba! One of Africa's most impressive snakes.",
    "מדהים, {name}! עברתם את יער הגשם.": "Amazing, {name}! You made it through the rainforest.",
    "דרגה חדשה: מומחי זוחלים. הבא בתור - יער באירופה... ושם יש ציידים.":
        "New rank: Reptile Expert. Next up - a forest in Europe... and there are hunters there.",

    # ---------------------------------------------------------------- story: chapter 3
    "ציידים ביער": "Hunters in the Forest",
    "{name}, באירופה יש ציידים שמניחים מלכודות ברזל. הסתכלו על הרצפה כל הזמן.":
        "{name}, in Europe there are hunters who set iron traps. Keep watching the ground.",
    "ואם תמצאו חיה במלכודת - שחררו אותה מהר (T), לפני שהציידים מגיעים.":
        "And if you find an animal in a trap - free it quickly (T), before the hunters come.",
    "הגעתם. חבר שלי מחכה לכם ליד המדורה ביער - הוא יעזור לכם.":
        "You're here. A friend of mine is waiting for you by the campfire in the forest - he'll help you.",
    "בלילה קשה לראות מלכודות. לכו לאט, ושימו את הפנס על הרצפה.":
        "Traps are hard to see at night. Walk slowly, and keep the flashlight on the ground.",
    "לפגוש את החבר ליד המדורה": "Meet the friend at the campfire",
    "היי! גם אני רוצה להיות זואולוג. יש לי פנס חזק - אני אראה לכם איפה הנחשים.":
        "Hi! I want to be a zoologist too. I've got a strong flashlight - I'll show you where the snakes are.",
    "לשחרר חיה ממלכודת (T)": "Free an animal from a trap (T)",
    "הצלתם אותה! זואולוגים שומרים על כל בעלי החיים - לא רק על נחשים.":
        "You saved it! Zoologists protect all animals - not just snakes.",
    "לתפוס 3 מינים שונים של נחשים": "Catch 3 different snake species",
    "שלושה מינים! הספר שלנו מתמלא.": "Three species! Our book is filling up.",
    "בונוס: לתפוס נחש נמרי": "Bonus: catch a leopard snake",
    "נחש נמרי - אחד הנחשים היפים באירופה!": "A leopard snake - one of the most beautiful snakes in Europe!",
    "היה כיף! אני בא איתכם לאמריקה.": "That was fun! I'm coming with you to America.",
    "דרגה חדשה, {name}: זואולוגים בכירים. נשארה משלחת אחת - והכי קשה.":
        "New rank, {name}: Senior Zoologist. One expedition left - and the hardest one.",

    # ---------------------------------------------------------------- story: chapter 4
    "הנחש הנדיר בעולם": "The Rarest Snake in the World",
    "{name}, המשלחת האחרונה: המדבר באמריקה - ארץ העכסנים.": "{name}, the last expedition: the American desert - rattlesnake country.",
    "אומרים שבאי אחד ליד מקסיקו חי הנחש הנדיר בעולם... ואולי יש כאלה גם כאן.":
        "They say the rarest snake in the world lives on one island near Mexico... maybe there are some here too.",
    "תקשיבו... שומעים רעשן? זה עכסן - הוא מזהיר אותנו להתרחק.":
        "Listen... hear a rattle? That's a rattlesnake - it's warning us to keep away.",
    "נחשי מלך אוכלים עכסנים, ובואות חונקות. כל נחש כאן שונה - השתמשו בספר!":
        "Kingsnakes eat rattlesnakes, and boas squeeze. Every snake here is different - use the book!",
    "הלילה! בואו נחפש.": "It's night! Let's search.",
    "לתפוס עכסן": "Catch a rattlesnake",
    "עכסן": "rattlesnake",
    "עכסן בשק! שמעתם איך הרעשן שלו עבד?": "A rattlesnake in the bag! Did you hear its rattle going?",
    "להשתחרר מנחש חונק (רווח)": "Break free from a constrictor (Space)",
    "השתחררתם! נחשים חונקים לא ארסיים, אבל הם חזקים מאוד.": "You broke free! Constrictors aren't venomous, but they're very strong.",
    "בונוס: למצוא את עכסן סנטה קטלינה": "Bonus: find the Santa Catalina rattlesnake",
    "לא ייאמן, {name}! הנחש הנדיר בעולם!": "Unbelievable, {name}! The rarest snake in the world!",
    "שמעתם את זה? משהו גדול רועש בקניון...": "Did you hear that? Something big is making noise in the canyon...",
    "זה השור הגדול! כשהוא מגרד ברגל - הוא עומד להסתער. זוזו הצידה, ותכו כשהוא מסוחרר.":
        "It's the Great Bull! When he paws the ground - he's about to charge. Step aside, and hit him while he's dizzy.",
    "הצלחנו! ותראו את הנחש הזה... אני לא מכיר אותו!": "We did it! And look at this snake... I don't recognise it!",
    "גם אני לא! גיליתם זן חדש של נחש!": "Neither do I! You've discovered a new species of snake!",
    "{name}, מגיע לכם התואר: הזואולוגים המצליחים בעולם. אני כל כך גאה בכם!":
        "{name}, you've earned the title: the World's Greatest Zoologist. I'm so proud of you!",

    # ---------------------------------------------------------------- story: one-off tips
    "נשיכה של נחש לא ארסי - כואב, אבל לא מסוכן. שוטפים את הפצע וממשיכים.":
        "A bite from a non-venomous snake - it hurts, but it's not dangerous. Wash the wound and carry on.",
    "זה נחש חונק - הוא לא ארסי! לחצו רווח שוב ושוב כדי לפרום את הליפופים.":
        "That's a constrictor - it's not venomous! Press Space again and again to unwind its coils.",
    "ארס חלש - היד תתנפח קצת ותעבור. לא צריך נסיוב.": "Weak venom - your arm will swell a little and it will pass. No antivenom needed.",
    "הוכשתם מנחש ארסי! V לנסיוב אם לקחתם אותו. בטבע - מיד לבית חולים!":
        "You were bitten by a venomous snake! V for antivenom if you brought it. In real life - straight to hospital!",
    "ארס עצבי - זה הכי מסוכן! נסיוב עכשיו (V), ואם אין - חבישה (F)!":
        "Nerve venom - the most dangerous kind! Antivenom now (V), and if you have none - bandages (F)!",
    "מלכודת! ביער מסתכלים על הרצפה כשהולכים.": "A trap! In the forest, watch the ground as you walk.",
    "ציידים מתקרבים! שחררו את החיה מהר - T!": "Hunters are coming! Free the animal fast - T!",
    "תצפית נדירה מאוד - שווה 200 נקודות!": "A very rare sighting - worth 200 points!",

    # ---------------------------------------------------------------- animals / stages / places
    "גרביל": "Gerbil",
    "ירבוע": "Jerboa",
    "חולדת קנגורו": "Kangaroo Rat",
    "צפרדע": "Frog",
    "שועל": "fox",
    "ארנבת": "hare",
    "גירית": "badger",
    "אסיה - מדבר": "Asia - Desert",
    "למדבר באסיה": "to the desert in Asia",
    "אפריקה - יער": "Africa - Forest",
    "ליער באפריקה": "to the forest in Africa",
    "אירופה - יער": "Europe - Forest",
    "ליער באירופה": "to the forest in Europe",
    "אמריקה - מדבר": "America - Desert",
    "למדבר באמריקה": "to the desert in America",
    "אסיה": "Asia",
    "אפריקה": "Africa",
    "אירופה": "Europe",
    "אמריקה": "America",
    "למדבר": "the desert",
    "ליער": "the forest",

    # ---------------------------------------------------------------- settings menu / exit
    "הגדרות": "Settings",
    "הגדרות צליל": "Settings",
    "עוצמה כללית": "Master volume",
    "מוזיקה": "Music",
    "אפקטים": "Sound effects",
    "צלילי רקע (טבע ונסיעה)": "Background (nature & travel)",
    "קולות בשיחות": "Voices in conversations",
    "שפה / Language": "Language / שפה",
    "עברית": "עברית",
    "Tab - עברית": "Tab - עברית",
    "חזרה למשחק": "Back to the game",
    "יציאה מהמשחק": "Exit the game",
    "לא נמצא התקן שמע": "No audio device found",
    "הצלילים מושתקים - M להפעלה": "Sound is muted - M to turn it on",
    "פועל": "On",
    "כבוי": "Off",
    "↑↓ בחירה · ←→ שינוי · Enter אישור · M השתקה · Esc חזרה": "↑↓ choose · ←→ change · Enter select · M mute · Esc back",
    "הצלילים כבויים (M)": "Sound off (M)",
    "הצלילים פועלים (M)": "Sound on (M)",
    "לצאת מהמשחק?": "Exit the game?",
    "Enter - כן · Esc - לא": "Enter - yes · Esc - no",
    "יציאה": "Exit",
    "סגירת המשחק": "Close the game",

    # ---------------------------------------------------------------- house items
    "נעלי טיולים": "Hiking boots",
    "שק לנחשים": "Snake bag",
    "מקל נחשים": "Snake hook",
    "ספר זיהוי נחשים": "Snake field guide",
    "ערכת עזרה ראשונה": "First-aid kit",
    "נסיוב נגד ארס": "Antivenom",

    # ---------------------------------------------------------------- messages
    "התארגנו לטיול! אספו ציוד עם Enter": "Get ready for the trip! Pick up gear with Enter",
    " זהירות ממלכודות של ציידים!": " Watch out for hunters' traps!",
    "אמא הנחשה הגדולה! רווח = מכה עם המקל": "The Big Mother Snake! Space = hit with the hook",
    "השור הגדול! זוזו הצידה כשהוא מסתער, ותכו כשהוא מסוחרר": "The Great Bull! Step aside when he charges, and hit him while he's dizzy",
    "צריך את ספר זיהוי הנחשים - הוא נמצא בבית": "You need the snake field guide - it's at home",
    "אין לכם ערכת עזרה ראשונה - היא נמצאת בבית": "You don't have a first-aid kit - it's at home",
    "ערכת העזרה הראשונה ריקה - תתמלא כשתחזרו הביתה": "The first-aid kit is empty - it refills when you get home",
    "אתם לא מורעלים - שמרו את הנסיוב להכשה": "You're not poisoned - save the antivenom for a bite",
    "זו רק נפיחות קלה מארס חלש - תעבור לבד, חבל על נסיוב": "It's only light swelling from weak venom - it will pass, don't waste antivenom",
    "אין נסיוב! קנו חיים (H) או חבשו (F) עד שהארס ייגמר": "No antivenom! Buy health (H) or bandage up (F) until the venom wears off",
    "החיים כבר במקסימום": "Health is already full",
    "חסר: ": "Missing: ",
    "השלימו קודם את המשימות בבית (ברשימה למעלה)": "Finish the home missions first (in the list above)",
    "יוצאים בלי ספר - לא תדעו איזה נחש מצאתם": "Leaving without the book - you won't know which snake you found",
    "הטרריום ריק. תפסו נחש בשטח ותוכלו לגדל אותו כאן": "The terrarium is empty. Catch a snake in the field and you can keep it here",
    "צריך לגלות מה הנחש אוכל - תפסו בעלי חיים קטנים בשטח": "You need to find out what the snake eats - catch small animals in the field",
    "הנחש עדיין כרוך על היד - לחצו רווח!": "The snake is still wrapped around your arm - press Space!",
    "החבר: היי! אני אבוא איתך ואראה לך איפה יש נחשים": "Friend: Hi! I'll come with you and show you where the snakes are",
    "צריך קודם להרים נחש עם Enter": "First pick up a snake with Enter",
    "רגע! הנחש עדיין מנסה להכיש": "Wait! The snake is still trying to bite",
    "השתחררתי!": "I'm free!",
    "פרמתם את הליפופים! עכשיו E לשק": "You unwound the coils! Now E for the bag",
    "הצמדתם את הראש עם המקל - לא הוכשתם!": "You pinned the head with the hook - no bite!",
    "שחררתם אותו": "You let it go",
    "אין נחש קרוב": "No snake nearby",
    "הנחש מנסה להכיש! מהר - רווח!": "The snake is trying to bite! Quick - Space!",
    "מזל! הנחש רגוע ולא מנסה להכיש": "Lucky! The snake is calm and doesn't try to bite",
    "נחש לא מזוהה": "Unidentified snake",
    " + בונוס ביצים!": " + eggs bonus!",
    " + בונוס זוג מזדווג!": " + mating pair bonus!",
    " + בונוס טורף!": " + hunting bonus!",
    "יש לכם 100 נקודות - עכשיו השלימו את שאר המשימות ברשימה, ואז נמשיך.":
        "You have 100 points - now finish the rest of the missions on the list, and then we'll move on.",
    "100 נקודות! נפתחה מערה - עקבו אחרי החץ": "100 points! A cave has opened - follow the arrow",
    "100 נקודות! השור הגדול מחכה בקניון - עקבו אחרי החץ": "100 points! The Great Bull is waiting in the canyon - follow the arrow",
    "אין חיה במלכודת קרובה": "No trapped animal nearby",
    "לילה! הנחשים יצאו. חפשו עם הפנס (העכבר)": "Night! The snakes are out. Search with the flashlight (mouse)",
    "הנחש": "The snake",
    "V לנסיוב!": "V for antivenom!",
    "אין נסיוב - חבשו (F) או קנו חיים (H)": "No antivenom - bandage up (F) or buy health (H)",
    "איי! סתם שריטה": "Ouch! Just a scratch",
    "הוא מתכרך עליי!": "It's wrapping around me!",
    "אוי, היד מתנפחת": "Oh, my arm is swelling",
    "אאאה! זה שורף!": "Aaah! It burns!",
    "הראש... מסתובב...": "My head... is spinning...",
    "נחש קפץ עליכם מהעץ! מהר - רווח!": "A snake dropped on you from a tree! Quick - Space!",

    # ---------------------------------------------------------------- guide book
    "יבשת": "Continent",
    "אורך": "Length",
    "נדירות": "Rarity",
    " - הנחש הנדיר בעולם!": " - the rarest snake in the world!",
    "חי": "Lives",
    "על עצים ושיחים": "in trees and bushes",
    "על הקרקע": "on the ground",
    "עוד לא נתפס": "Not caught yet",
    "סכנה": "Danger",
    "מה הוא אוכל בטבע": "What it eats in the wild",
    "איך מאכילים אותו": "How to feed it",
    " נחש ארסי: מטפלים בו רק עם מקל נחשים, ולעולם לא ביד.": " A venomous snake: handle it only with a snake hook, never by hand.",
    "הידעתם?": "Did you know?",
    "חץ שמאלה: הדף הבא · חץ ימינה: הדף הקודם · מקשים 1-4: יבשת · B: סגירה":
        "Left arrow: next page · Right arrow: previous page · Keys 1-4: continent · B: close",

    # ---------------------------------------------------------------- dialogue box / quests
    "Enter - המשך": "Enter - continue",
    " · Tab - דילוג": " · Tab - skip",
    "כל המשימות הושלמו!": "All missions complete!",
    "הבא: ": "Next: ",

    # ---------------------------------------------------------------- title / name screens
    "נחשים": "SNAKES",
    "מסע של זואולוג צעיר בארבע יבשות": "A young zoologist's journey across four continents",
    "מה השם שלך?": "What's your name?",
    "פרופסור אלונה תקרא לך בשם הזה במשחק": "Professor Alona will call you by this name in the game",
    "הקלידו את השם שלכם": "Type your name",
    "המטרות במשחק": "Goals of the game",
    "למצוא כמה שיותר נחשים - והכי נדירים - ולהפוך לזואולוג המצליח בעולם":
        "Find as many snakes as you can - the rarer the better - and become the world's greatest zoologist",
    "4 שלבים: אסיה, אפריקה, אירופה ואמריקה. בכל שלב צוברים 100 נקודות":
        "4 stages: Asia, Africa, Europe and America. Earn 100 points in each stage",
    "נקודות לפי נדירות: 1, 2, 10 - ו-100 לנחש הנדיר בעולם. ביצים, זיווג או טריפה = 200":
        "Points by rarity: 1, 2, 10 - and 100 for the rarest snake in the world. Eggs, mating or hunting = 200",
    "בוסים: אמא הנחשה הגדולה במערה באסיה, והשור הגדול בקניון באמריקה":
        "Bosses: the Big Mother Snake in a cave in Asia, and the Great Bull in a canyon in America",
    "להיזהר מהכשות: מצמידים את הראש עם רווח. נסיוב ועזרה ראשונה לוקחים מהבית":
        "Beware of bites: pin the head with Space. Bring antivenom and first aid from home",
    "אפשר לגדל נחש בטרריום בבית - אבל צריך לגלות מה הוא אוכל":
        "You can keep a snake in a terrarium at home - but you have to find out what it eats",
    "מצב סיפור": "Story mode",
    "הרפתקה לחוקר המתחיל - מומלץ!": "An adventure for new explorers - recommended!",
    "משחק חופשי": "Free play",
    "כל השלבים, בלי הדרכה": "All stages, no guidance",
    "WASD תזוזה · עכבר מבט ופנס · Enter להרים · E לשק · רווח להצמיד · F/V טיפול · H חיים · B ספר · Esc הגדרות":
        "WASD move · Mouse look & flashlight · Enter pick up · E bag · Space pin · F/V treat · H health · B book · Esc settings",
    "חיצים / 1-3 - בחירה · Enter - התחלה · Tab - English": "Arrows / 1-3 - choose · Enter - start · Tab - עברית",
    
    # ---------------------------------------------------------------- house / travel
    "דלת - לאוטו": "To the car",
    "שבע": "full",
    "רעב": "hungry",
    "טרריום - ריק": "Terrarium - empty",
    " (רשות)": " (optional)",
    "נוסעים לשדה התעופה...": "Driving to the airport...",
    "טסים הביתה...": "Flying home...",
    "בית": "Home",
    "1 נקודות": "1 point",
    "Enter - דילוג": "Enter - skip",

    # ---------------------------------------------------------------- field labels / HUD / hints
    " - נדיר!": " - rare!",
    "חבר": "Friend",
    "שם! נחש!": "There! A snake!",
    "תקועים במלכודת!": "Stuck in a trap!",
    "רווח!": "Space!",
    "מערה": "Cave",
    "קניון": "Canyon",
    "נתפסתם! הציידים הכניסו אתכם לכלוב": "Caught! The hunters put you in a cage",
    "השור הגדול": "The Great Bull",
    "אמא הנחשה הגדולה": "The Big Mother Snake",
    "מורעלים": "Poisoned",
    "ארס דם": "Blood venom",
    "נפיחות": "Swelling",
    "לילה": "Night",
    "לקחת": "take",
    "להאכיל": "feed",
    "לשים נחש בטרריום": "put a snake in the terrarium",
    "תזוזה": "move",
    "מבט": "look",
    "ספר": "book",
    "רווח": "Space",
    "להשתחרר": "break free",
    "להצמיד": "pin",
    "לשק": "bag it",
    "לשחרר": "let go",
    "להיכנס": "enter",
    "לשחרר מהמלכודת": "free from the trap",
    "לדבר עם החבר": "talk to the friend",
    "להרים": "pick up",
    "פנס": "flashlight",
    "מכה": "hit",
    "עכבר": "Mouse",
    "כיוון": "aim",
    "נסיוב": "antivenom",
    "עזרה ראשונה": "first aid",
    "לקנות חיים": "buy health",
    "סגירת משימות": "close missions",
    "משימות": "missions",
    "לצאת לאוטו": "Go out to the car",

    # ---------------------------------------------------------------- end screens
    "ניצחתם את אמא הנחשה הגדולה!": "You beat the Big Mother Snake!",
    "Enter - חוזרים הביתה ויוצאים לשלב הבא": "Enter - head home and set out for the next stage",
    "זן חדש!": "New species!",
    "תעודת זואולוג": "Zoologist Certificate",
    "ניצחתם את השור הגדול!": "You beat the Great Bull!",
    "ומצאתם זן חדש של נחשים - שעוד אף אחד לא ראה": "And you found a new species of snake - one nobody has ever seen",
    "אתם והחבר שלכם - הזואולוגים המצליחים בעולם!": "You and your friend - the world's greatest zoologists!",
    "החיים נגמרו...": "Out of health...",
    "R - לשחק שוב | Esc - הגדרות ויציאה": "R - play again | Esc - settings & exit",
    "Snakes - נחשים": "Snakes",
}

TEMPLATES = {
    "שלב {}: {}. אפשר לטפל בנחש בטרריום, ואז לאוטו": "Stage {}: {}. You can tend the snake in the terrarium, then head to the car",
    "הגענו {}. מחכים ללילה - אז הנחשים יוצאים.{}": "We've reached {}. Waiting for night - that's when the snakes come out.{}",
    "דילוג סודי! עברתם לשלב {}: {}": "Secret skip! You moved on to stage {}: {}",
    "משימה הושלמה: {}": "Mission complete: {}",
    "חבשתם את עצמכם: +{} חיים (נשארו {})": "You bandaged yourself: +{} health ({} left)",
    "הזרקתם נסיוב - ההרעלה נעצרה (נשארו {})": "You injected antivenom - the poisoning stopped ({} left)",
    "צריך {} נקודות כדי לקנות חיים": "You need {} points to buy health",
    "+{} חיים": "+{} health",
    "לקחת ערכת עזרה ראשונה: F = +{} חיים ({} שימושים, מתמלא בבית)":
        "Took the first-aid kit: F = +{} health ({} uses, refills at home)",
    "לקחת נסיוב: V = עוצר הרעלה מהכשה ({} מנות, מתמלא בבית)":
        "Took the antivenom: V = stops poisoning from a bite ({} doses, refills at home)",
    "לקחת: {}": "Took: {}",
    "{} עבר לגור בטרריום! עכשיו צריך לגלות מה הוא אוכל": "{} moved into the terrarium! Now find out what it eats",
    "{} שבע ומרוצה": "{} is full and happy",
    "{} אכל {}! +{} נקודות": "{} ate {}! +{} points",
    "לפי הספר, {} אוכל {}. תפסו כאלה בשטח": "According to the book, {} eats {}. Catch some in the field",
    "{} לא רוצה {}. צריך לגלות מה הוא אוכל": "{} doesn't want {}. Find out what it eats",
    "תפסתם {}! E - לשק": "Caught: {}! E - into the bag",
    "{} בשק! +{} (אפשר להאכיל בו נחש בטרריום)": "{} in the bag! +{} (you can feed it to a snake in the terrarium)",
    " ({}, אוכל {})": " ({}, eats {})",
    "{} בשק! +{}": "{} in the bag! +{}",
    "שחררתם את ה{} מהמלכודת! +{}": "You freed the {} from the trap! +{}",
    "שוחררתם מהכלוב. -{} נקודות. היזהרו מהציידים!": "You were let out of the cage. -{} points. Watch out for the hunters!",
    "דרכתם על מלכודת! -{} חיים. הסתכלו על הרצפה": "You stepped on a trap! -{} health. Watch the ground",
    "{} נשך: -{}. לא ארסי - רק שריטה. E לשק": "{} bit you: -{}. Not venomous - just a scratch. E for the bag",
    "{} מתכרך על היד ולוחץ! לחצו רווח שוב ושוב כדי להשתחרר": "{} is coiling around your arm and squeezing! Press Space again and again to break free",
    "{}: ארס חלש -{}. נפיחות קלה שתעבור לבד. E לשק": "{}: weak venom -{}. Light swelling that will pass by itself. E for the bag",
    "הכשה ארסית -{}! ארס דם: נפיחות, צליעה והרעלה. {}": "Venomous bite -{}! Blood venom: swelling, limping and poisoning. {}",
    "הכשה מסוכנת! ארס עצבי: הראייה מיטשטשת והחיים יורדים מהר. {}":
        "Dangerous bite! Nerve venom: your vision blurs and health drops fast. {}",
    "ציידים שמעו את המלכודת! שחררו את ה{} מהר - T": "Hunters heard the trap! Free the {} fast - T",
    "{} נקודות": "{} points",
    "נתפס ×{}": "Caught ×{}",
    "במשחק: תפסו {} ושימו בשק, ואז האכילו אותו בטרריום בבית.": "In the game: catch {} and bag them, then feed it in the terrarium at home.",
    "פרק {}: {}": "Chapter {}: {}",
    "נוסעים {}...": "Driving {}...",
    "טסים ל{}...": "Flying to {}...",
    "ציידים מתקרבים! נשארו {} שניות לשחרר את החיה": "Hunters are coming! {} seconds left to free the animal",
    "רווח! עוד {}": "Space! {} more",
    "-{} נקודות · משתחררים בעוד {}": "-{} points · free in {}",
    "שלב {} · {}": "Stage {} · {}",
    "{} נק'": "{} pts",
    "התקדמות: {} / {}": "Progress: {} / {}",
    "ללילה: {} שניות": "Night in: {} s",
    "נחשים: {} · חיות: {}": "Snakes: {} · Animals: {}",
    "שלב {} הושלם!": "Stage {} complete!",
    "פרק {} הושלם!": "Chapter {} complete!",
    "הבא בתור: שלב {} - {}": "Next up: stage {} - {}",
    'נקודות בשלב: {} · סה"כ נחשים: {}': "Points this stage: {} · Total snakes: {}",
    "דרגה חדשה: {}": "New rank: {}",
    "הנחש הכי נדיר שתפסתם: {}": "The rarest snake you caught: {}",
    "דרגה: {} · משימות בונוס: {} / {}": "Rank: {} · Bonus missions: {} / {}",
    "נחשים שנתפסו: {} · חיות: {}": "Snakes caught: {} · Animals: {}",
    "Enter - המשך ({})": "Enter - continue ({})",
}
