from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory
from app.models.assessment import AnswerOption, Question, Test
from app.models.content import Course, Lesson, Subject
from app.services.admin_service import ensure_default_admin
from app.services.utils import slugify_uz

logger = logging.getLogger(__name__)

SEED_SUBJECTS = [
    {
        "name": "Matematika",
        "icon": "🧮",
        "description": "Algebra, geometriya, tenglamalar va mantiqiy masalalarni noldan mukammal o‘rganing.",
        "course_title": "Matematika: To‘liq asosiy kurs",
        "course_desc": "Sonlar nazariyasi, algebraik ifodalar, tenglamalar va geometriya asoslari bo‘yicha video darsliklar to‘plami.",
        "lessons": [
            ("Natural va butun sonlar", "Sonlar ustida amallar, bo‘linish belgilari va EKUB/EKUK."),
            ("Kasrlar va foizlar", "Oddiy va o‘nli kasrlar, nisbat, proporsiya va foiz masalalari."),
            ("Chiziqli va kvadrat tenglamalar", "Diskriminant, Viyet teoremasi va amaliy masalalar."),
            ("Funksiyalar va grafiklar", "Chiziqli, kvadratik funksiyalar va ularning xossalari."),
            ("Geometriya asoslari", "Uchburchaklar, to‘rtburchaklar, aylana va yuzalarni hisoblash."),
        ],
        "questions": [
            (
                "2x + 6 = 18 tenglamaning ildizini toping.",
                "2x = 12, demak x = 6.",
                [("A", "4", False), ("B", "6", True), ("C", "8", False), ("D", "12", False)],
            ),
            (
                "24 va 36 sonlarining EKUBi nechaga teng?",
                "24 = 2³×3, 36 = 2²×3², EKUB = 2²×3 = 12.",
                [("A", "6", False), ("B", "8", False), ("C", "12", True), ("D", "72", False)],
            ),
            (
                "250 sonining 20 foizi nechaga teng?",
                "250 × 0.20 = 50.",
                [("A", "40", False), ("B", "45", False), ("C", "50", True), ("D", "60", False)],
            ),
            (
                "To‘g‘ri burchakli uchburchak katetlari 3 sm va 4 sm bo‘lsa, gipotenuza nechaga teng?",
                "Pifagor teoremasiga ko‘ra √(3² + 4²) = √25 = 5 sm.",
                [("A", "5 sm", True), ("B", "6 sm", False), ("C", "7 sm", False), ("D", "12 sm", False)],
            ),
        ],
    },
    {
        "name": "Fizika",
        "icon": "⚛️",
        "description": "Mexanika, termodinamika, elektr, magnetizm va optika qonuniyatlarini sodda tilda o‘rganing.",
        "course_title": "Fizika: Mexanika va Elektr asoslari",
        "course_desc": "Kundalik hayot va imtihonlar uchun muhim fizik qonunlar, formulalar va masala yechish usullari.",
        "lessons": [
            ("Kinematika va harakat turlari", "Tezlik, tezlanish va to‘g‘ri chiziqli tekis harakat."),
            ("Nyuton qonunlari va dinamika", "Kuch, massa, inersiya va tortishish qonuni."),
            ("Ish, energiya va quvvat", "Kinetik va potensial energiya, saqlanish qonuni."),
            ("Elektr toki va Om qonuni", "Tok kuchi, kuchlanish, qarshilik va zanjirlar."),
        ],
        "questions": [
            (
                "Xalqaro birliklar tizimi (SI) da kuchning birligi nima?",
                "Kuch Nyuton (N) da o‘lchanadi.",
                [("A", "Joul", False), ("B", "Vatt", False), ("C", "Nyuton", True), ("D", "Paskal", False)],
            ),
            (
                "Om qonuni formulasi qaysi javobda to‘g‘ri berilgan?",
                "Zanjirning bir qismi uchun tok kuchi I = U / R.",
                [("A", "I = U / R", True), ("B", "I = U · R", False), ("C", "R = U · I", False), ("D", "U = I / R", False)],
            ),
            (
                "Yorug‘likning vakuumdagi tezligi taxminan nechaga teng?",
                "c ≈ 300 000 km/s = 3 × 10⁸ m/s.",
                [("A", "3 × 10⁶ m/s", False), ("B", "3 × 10⁸ m/s", True), ("C", "3 × 10⁵ m/s", False), ("D", "340 m/s", False)],
            ),
            (
                "Massasi 2 kg bo‘lgan jism 3 m/s tezlik bilan harakatlanmoqda. Kinetik energiyasini toping.",
                "Ek = mv² / 2 = 2 × 9 / 2 = 9 J.",
                [("A", "6 J", False), ("B", "9 J", True), ("C", "12 J", False), ("D", "18 J", False)],
            ),
        ],
    },
    {
        "name": "Kimyo",
        "icon": "🧪",
        "description": "Atom tuzilishi, davriy sistema, kimyoviy bog‘lanish va organik kimyo asoslari.",
        "course_title": "Kimyo: Umumiy va Anorganik kimyo",
        "course_desc": "Mendeleyev davriy jadvalidan tortib oksidlanish-qaytarilish reaksiyalarigacha to‘liq kurs.",
        "lessons": [
            ("Atom tuzilishi va davriy qonun", "Proton, neytron, elektron va davriy jadval."),
            ("Kimyoviy bog‘lanish turlari", "Kovalent, ion va metall bog‘lanish."),
            ("Oksidlar, asoslar, kislotalar va tuzlar", "Anorganik birikmalarning sinflanishi."),
            ("Eritmalar va molyar konsentratsiya", "Mol tushunchasi va eritma masalalari."),
        ],
        "questions": [
            (
                "Suv molekulasining kimyoviy formulasi qaysi?",
                "Suv ikki vodorod va bir kislorod atomidan iborat: H₂O.",
                [("A", "CO₂", False), ("B", "H₂O", True), ("C", "NaCl", False), ("D", "H₂SO₄", False)],
            ),
            (
                "Kislorodning nisbiy atom massasi nechaga teng?",
                "O = 16.",
                [("A", "12", False), ("B", "14", False), ("C", "16", True), ("D", "32", False)],
            ),
            (
                "Kislotali muhitda pH qiymati qanday bo‘ladi?",
                "Neytral muhit pH = 7, kislotali muhit pH < 7.",
                [("A", "pH < 7", True), ("B", "pH = 7", False), ("C", "pH > 7", False), ("D", "pH = 14", False)],
            ),
            (
                "Osh tuzining kimyoviy nomi nima?",
                "NaCl — natriy xlorid.",
                [("A", "Natriy gidroksid", False), ("B", "Natriy xlorid", True), ("C", "Kaliy sulfat", False), ("D", "Kalsiy karbonat", False)],
            ),
        ],
    },
    {
        "name": "Biologiya",
        "icon": "🧬",
        "description": "Hujayra biologiyasi, genetika, o‘simliklar va odam anatomiyasi bo‘yicha tizimli bilimlar.",
        "course_title": "Biologiya: Hujayra va Genetika",
        "course_desc": "Tirik organizmlarning tuzilishi, DNK, irsiyat qonunlari va ekologiya asoslari.",
        "lessons": [
            ("Hujayra tuzilishi va organoidlar", "Yadro, mitoxondriya, ribosoma va membrana."),
            ("Fotosintez va hujayra nafas olishi", "Xloroplastlar va ATF sintezi."),
            ("Genetika va Mendel qonunlari", "Dominant va retsessiv belgilar, irsiyat."),
            ("Odam anatomiyasi: qon aylanish tizimi", "Yurak, tomirlar va qon tarkibi."),
        ],
        "questions": [
            (
                "Hujayraning «energetik stansiyasi» deb qaysi organoid ataladi?",
                "Mitoxondriyada ATF energiyasi sintezlanadi.",
                [("A", "Ribosoma", False), ("B", "Mitoxondriya", True), ("C", "Lizosoma", False), ("D", "Golji majmuasi", False)],
            ),
            (
                "Irsiy axborotni saqlovchi asosiy molekula qaysi?",
                "DNK irsiy axborotni saqlaydi va nasldan naslga o‘tkazadi.",
                [("A", "DNK", True), ("B", "Glukoza", False), ("C", "Gemoglobin", False), ("D", "Kraxmal", False)],
            ),
            (
                "Odam yuragi nechta kameradan iborat?",
                "Sutemizuvchilar va odam yuragi 4 kamerali (2 bo‘lmacha, 2 qorincha).",
                [("A", "2 ta", False), ("B", "3 ta", False), ("C", "4 ta", True), ("D", "5 ta", False)],
            ),
            (
                "O‘simliklarda fotosintez jarayoni qaysi organoidda kechadi?",
                "Xloroplastlardagi xlorofill yorug‘lik energiyasini yutadi.",
                [("A", "Xloroplast", True), ("B", "Vakuola", False), ("C", "Yadrocha", False), ("D", "Sentriola", False)],
            ),
        ],
    },
    {
        "name": "Ingliz tili",
        "icon": "🇬🇧",
        "description": "English Grammar, Vocabulary, Listening va IELTS imtihoniga samarali tayyorgarlik.",
        "course_title": "Ingliz tili: Elementary dan Intermediate gacha",
        "course_desc": "Zamonlar tizimi, artikllar, modal fe‘llar va kundalik muloqot iboralari.",
        "lessons": [
            ("To be fe‘li va Present Simple", "Shaxs olmoshlari, hozirgi oddiy zamon va kundalik gaplar."),
            ("Present Continuous va Past Simple", "Davomli va o‘tgan zamonlarni farqlash."),
            ("Articles (a, an, the) va Nouns", "Sanaladigan va sanalmaydigan otlar, artikl qoidalari."),
            ("Modal Verbs (can, must, should)", "Ruxsat, majburiyat va maslahat berish."),
        ],
        "questions": [
            (
                "To‘g‘ri variantni tanlang: She ___ to school every day.",
                "Present Simple 3-shaxs birlikda fe'lga -s/-es qo'shiladi: goes.",
                [("A", "go", False), ("B", "goes", True), ("C", "going", False), ("D", "gone", False)],
            ),
            (
                "«I ___ a book right now.» gapini to‘ldiring.",
                "«right now» Present Continuous ni bildiradi: am reading.",
                [("A", "read", False), ("B", "am reading", True), ("C", "reads", False), ("D", "was read", False)],
            ),
            (
                "Qaysi so‘z oldidan «an» artikli ishlatiladi?",
                "Unli tovush bilan boshlanuvchi so‘z oldidan «an» qo‘yiladi: an apple.",
                [("A", "book", False), ("B", "car", False), ("C", "apple", True), ("D", "pen", False)],
            ),
            (
                "«Child» so‘zining ko‘plik shakli qaysi?",
                "Noto‘g‘ri ko‘plik shakli: child -> children.",
                [("A", "childs", False), ("B", "childes", False), ("C", "children", True), ("D", "childrens", False)],
            ),
        ],
    },
    {
        "name": "Ona tili",
        "icon": "🇺🇿",
        "description": "O‘zbek tili fonetikasi, leksikasi, grammatikasi, imlo va punktuatsiya qoidalari.",
        "course_title": "Ona tili: Davlat imtihoniga tayyorgarlik",
        "course_desc": "So‘z turkumlari, gap bo‘laklari, qo‘shma gaplar va imlo qoidalarini puxta o‘rganish.",
        "lessons": [
            ("Fonetika va orfografiya", "Unli va undosh tovushlar, bo‘g‘in va imlo me‘yorlari."),
            ("Leksikologiya va ma‘no ko‘chishi", "Sinonim, antonim, omonim va iboralar."),
            ("So‘z turkumlari: Ot, Sifat, Son", "Mustaqil so‘z turkumlarining grammatik xususiyatlari."),
            ("Sintaksis va tinish belgilari", "Gap bo‘laklari, qo‘shma gap va punktuatsiya."),
        ],
        "questions": [
            (
                "O‘zbek adabiy tilida nechta unli tovush bor?",
                "O‘zbek tilida 6 ta unli tovush bor: a, o, i, u, o‘, e.",
                [("A", "5 ta", False), ("B", "6 ta", True), ("C", "8 ta", False), ("D", "10 ta", False)],
            ),
            (
                "Ma‘nosi bir-biriga zid bo‘lgan so‘zlar nima deyiladi?",
                "Qarama-qarshi ma‘noli so‘zlar antonim deyiladi.",
                [("A", "Sinonim", False), ("B", "Omonim", False), ("C", "Antonim", True), ("D", "Paronim", False)],
            ),
            (
                "«Yaxshi» so‘zi qaysi so‘z turkumiga mansub?",
                "Narsaning belgisini bildirgan so‘z — sifat.",
                [("A", "Ot", False), ("B", "Sifat", True), ("C", "Fe‘l", False), ("D", "Ravish", False)],
            ),
            (
                "Qaysi so‘z imlo jihatidan to‘g‘ri yozilgan?",
                "«Ma’naviyat» so‘zi tutuq belgisi bilan yoziladi.",
                [("A", "Manaviyat", False), ("B", "Ma’naviyat", True), ("C", "Manaviyyat", False), ("D", "Ma‘naviyyat", False)],
            ),
        ],
    },
    {
        "name": "Adabiyot",
        "icon": "📖",
        "description": "Mumtoz va zamonaviy o‘zbek adabiyoti hamda jahon adabiyotining sara asarlari.",
        "course_title": "Adabiyot: Mumtoz va Yangi davr adabiyoti",
        "course_desc": "Alisher Navoiy, Bobur, Abdulla Qodiriy, Cho‘lpon va boshqa adiblar ijodi tahlili.",
        "lessons": [
            ("Xalq og‘zaki ijodi va dostonchilik", "Maqol, topishmoq, ertak va «Alpomish» dostoni."),
            ("Alisher Navoiy hayoti va «Xamsa»", "«Hayrat ul-abror», «Farhod va Shirin», «Layli va Majnun»."),
            ("Jadid adabiyoti namoyandalari", "Abdulla Qodiriy, Fitrat, Cho‘lpon va «O‘tkan kunlar»."),
            ("Zamonaviy o‘zbek she‘riyati va nasri", "Erkin Vohidov, Abdulla Oripov, O‘tkir Hoshimov."),
        ],
        "questions": [
            (
                "«Xamsa» asarining muallifi kim?",
                "Turkiy tilda ilk «Xamsa»ni Alisher Navoiy yaratgan.",
                [("A", "Zahiriddin Bobur", False), ("B", "Alisher Navoiy", True), ("C", "Lutfiy", False), ("D", "Mashrab", False)],
            ),
            (
                "«O‘tkan kunlar» romani muallifi kim?",
                "O‘zbek romanchiligi asoschisi Abdulla Qodiriy.",
                [("A", "Cho‘lpon", False), ("B", "Oybek", False), ("C", "Abdulla Qodiriy", True), ("D", "G‘afur G‘ulom", False)],
            ),
            (
                "«Boburnoma» asari qaysi janrda yozilgan?",
                "«Boburnoma» memuar (esdaliklar) janridagi tarixiy-badiiy asardir.",
                [("A", "Memuar nasr", True), ("B", "Drama", False), ("C", "Masal", False), ("D", "Ruboiy", False)],
            ),
            (
                "«Dunyoning ishlari» qissasining muallifi kim?",
                "O‘tkir Hoshimov qalamiga mansub mashhur asar.",
                [("A", "Pirimqul Qodirov", False), ("B", "O‘tkir Hoshimov", True), ("C", "Odil Yoqubov", False), ("D", "Said Ahmad", False)],
            ),
        ],
    },
    {
        "name": "Tarix",
        "icon": "🏛️",
        "description": "O‘zbekiston tarixi va Jahon tarixi bo‘yicha davrlar, sulolalar va muhim voqealar.",
        "course_title": "Tarix: O‘zbekiston va Jahon tarixi",
        "course_desc": "Qadimgi sivilizatsiyalardan tortib Amir Temur davri va Mustaqillik yillarigacha.",
        "lessons": [
            ("Qadimgi O‘rta Osiyo davlatlari", "Baqtriya, So‘g‘diyona, Xorazm va Buyuk Ipak yo‘li."),
            ("Ilk Renessans va Xorazmshohlar", "Al-Xorazmiy, Beruniy, Ibn Sino ilmiy merosi."),
            ("Amir Temur va Temuriylar davri", "Markazlashgan davlat, Ulug‘bek rasadxonasi."),
            ("Mustaqil O‘zbekiston tarixi", "1991-yil 1-sentabr va davlat ramzlari."),
        ],
        "questions": [
            (
                "O‘zbekiston Respublikasining Mustaqillik kuni qachon nishonlanadi?",
                "1991-yil 31-avgustda e‘lon qilinib, 1-sentabr Mustaqillik kuni etib belgilangan.",
                [("A", "8-dekabr", False), ("B", "1-sentabr", True), ("C", "21-mart", False), ("D", "9-may", False)],
            ),
            (
                "«Algoritm» so‘zi qaysi buyuk alloma nomi bilan bog‘liq?",
                "Muhammad ibn Muso al-Xorazmiy nomi lotinchada Algoritmi shaklida tarqalgan.",
                [("A", "Al-Farg‘oniy", False), ("B", "Al-Xorazmiy", True), ("C", "Mirzo Ulug‘bek", False), ("D", "Ibn Sino", False)],
            ),
            (
                "Samarqandda mashhur rasadxonani kim qurdirgan?",
                "XV asrda Mirzo Ulug‘bek Samarqandda rasadxona bunyod etgan.",
                [("A", "Amir Temur", False), ("B", "Mirzo Ulug‘bek", True), ("C", "Jaloliddin Manguberdi", False), ("D", "Bobur", False)],
            ),
            (
                "«Tib qonunlari» asarining muallifi kim?",
                "Abu Ali ibn Sino tibbiyot bo‘yicha mashhur asar muallifi.",
                [("A", "Abu Rayhon Beruniy", False), ("B", "Abu Ali ibn Sino", True), ("C", "Imom Buxoriy", False), ("D", "Al-Farobiy", False)],
            ),
        ],
    },
    {
        "name": "Geografiya",
        "icon": "🌍",
        "description": "Materiklar, okeanlar, iqlim mintaqalari va O‘zbekiston iqtisodiy geografiyasi.",
        "course_title": "Geografiya: Tabiiy va Iqtisodiy geografiya",
        "course_desc": "Yer qobig‘i, atmosfera, gidrosfera hamda O‘zbekiston viloyatlari va tabiiy boyliklari.",
        "lessons": [
            ("Yerning shakli, xarita va masshtab", "Geografik koordinatalar: kenglik va uzunlik."),
            ("Litosfera va relyef shakllari", "Tog‘lar, tekisliklar va zilzilalar."),
            ("Okeanlar va materiklar geografiyasi", "Dunyo okeani va qit‘alarning tabiiy sharoiti."),
            ("O‘zbekiston tabiiy va iqtisodiy geografiyasi", "Daryolar, tog‘ tizmalari va sanoat markazlari."),
        ],
        "questions": [
            (
                "Yer yuzidagi eng katta okean qaysi?",
                "Tinch okeani maydoni bo‘yicha eng katta okeandir.",
                [("A", "Atlantika okeani", False), ("B", "Hind okeani", False), ("C", "Tinch okeani", True), ("D", "Shimoliy Muz okeani", False)],
            ),
            (
                "O‘zbekistonning eng uzun va sersuv daryosi qaysi?",
                "Amudaryo Markaziy Osiyodagi eng sersuv daryo.",
                [("A", "Zarafshon", False), ("B", "Amudaryo", True), ("C", "Chirchiq", False), ("D", "Qashqadaryo", False)],
            ),
            (
                "Dunyodagi eng baland tog‘ cho‘qqisi qaysi?",
                "Everest (Jomolungma) balandligi 8848 m.",
                [("A", "Everest", True), ("B", "Elbrus", False), ("C", "Kilimanjaro", False), ("D", "Monblan", False)],
            ),
            (
                "O‘zbekiston nechta davlat bilan chegaradosh?",
                "O‘zbekiston 5 ta davlat bilan chegaradosh (Qozog‘iston, Qirg‘iziston, Tojikiston, Afg‘oniston, Turkmaniston).",
                [("A", "4 ta", False), ("B", "5 ta", True), ("C", "6 ta", False), ("D", "7 ta", False)],
            ),
        ],
    },
    {
        "name": "Informatika",
        "icon": "💻",
        "description": "Sanoq sistemalari, mantiq asoslari, Python dasturlash tili va zamonaviy IT.",
        "course_title": "Informatika va Python dasturlash asoslari",
        "course_desc": "Kompyuter tuzilishi, ikkilik sanoq sistemasi, algoritmlar va Python dasturlash.",
        "lessons": [
            ("Axborot va sanoq sistemalari", "Bit, bayt va 2-lik, 10-lik, 16-lik sanoq sistemalari."),
            ("Algoritmlar va blok-sxemalar", "Chiziqli, tarmoqlanuvchi va takrorlanuvchi algoritmlar."),
            ("Python asoslari: O‘zgaruvchilar va shartlar", "int, str, list va if-elif-else konstruksiyalari."),
            ("Sikllar va funksiyalar", "for, while sikllari va def funksiyalar."),
        ],
        "questions": [
            (
                "1 bayt nechta bitga teng?",
                "Standart bo‘yicha 1 bayt = 8 bit.",
                [("A", "4 bit", False), ("B", "8 bit", True), ("C", "16 bit", False), ("D", "1024 bit", False)],
            ),
            (
                "O‘nlik sanoq sistemasidagi 10 soni ikkilik sanoq sistemasida qanday yoziladi?",
                "10 = 8 + 2 = 1010₂.",
                [("A", "1001", False), ("B", "1010", True), ("C", "1100", False), ("D", "1110", False)],
            ),
            (
                "Python tilida ekranga ma‘lumot chiqarish funksiyasi qaysi?",
                "print() funksiyasi konsolga chiqaradi.",
                [("A", "echo()", False), ("B", "print()", True), ("C", "input()", False), ("D", "write()", False)],
            ),
            (
                "Python tilida ro‘yxat (list) qaysi qavs bilan yaratiladi?",
                "Ro‘yxat kvadrat qavslar [ ] bilan yaratiladi.",
                [("A", "( )", False), ("B", "{ }", False), ("C", "[ ]", True), ("D", "< >", False)],
            ),
        ],
    },
    {
        "name": "Rus tili",
        "icon": "📘",
        "description": "Rus tili grammatikasi, rodlar, padejlar va kundalik muloqot amaliyoti.",
        "course_title": "Rus tili: Grammatika va So‘zlashuv",
        "course_desc": "Noldan boshlovchilar va bilimini mustahkamlashni istaganlar uchun tizimli kurs.",
        "lessons": [
            ("Alifbo, talaffuz va jins (Род)", "Мужской, женский va средний род qoidalari."),
            ("Olmoshlar va ko‘plik shakli", "Я, ты, он, она hamda otlarning ko‘pligi."),
            ("Fe‘l zamonlari (Настоящее и Прошедшее)", "Fe‘llarning tuslanishi va gap tuzish."),
            ("Padejlar tizimi asoslari", "Именительный, Родительный va Предложный padejlar."),
        ],
        "questions": [
            (
                "«Книга» so‘zi qaysi jinsga (род) tegishli?",
                "-а/-я bilan tugagan otlar odatda женский род bo‘ladi.",
                [("A", "Мужской род", False), ("B", "Женский род", True), ("C", "Средний род", False), ("D", "Ko‘plik", False)],
            ),
            (
                "«Окно» so‘zining jinsini aniqlang.",
                "-о/-е bilan tugagan otlar средний род bo‘ladi.",
                [("A", "Мужской род", False), ("B", "Женский род", False), ("C", "Средний род", True), ("D", "Aniqlanmaydi", False)],
            ),
            (
                "To‘g‘ri variantni tanlang: «Я ___ по-русски.»",
                "1-shaxs birlikda: я говорю.",
                [("A", "говорит", False), ("B", "говорю", True), ("C", "говоришь", False), ("D", "говорят", False)],
            ),
            (
                "«Salom» so‘zining rasmiy ruscha tarjimasi qaysi?",
                "«Здравствуйте» — rasmiy salomlashuv shakli.",
                [("A", "До свидания", False), ("B", "Спасибо", False), ("C", "Здравствуйте", True), ("D", "Пожалуйста", False)],
            ),
        ],
    },
    {
        "name": "Huquq",
        "icon": "⚖️",
        "description": "Davlat va huquq asoslari, O‘zbekiston Konstitutsiyasi, fuqarolik va mehnat huquqi.",
        "course_title": "Huquqshunoslik: Konstitutsiya va Qonunchilik",
        "course_desc": "Inson huquqlari, davlat hokimiyati tizimi, ma‘muriy va fuqarolik huquqi asoslari.",
        "lessons": [
            ("Davlat va huquq nazariyasi", "Huquq normalari, qonun ustuvorligi va huquqiy ong."),
            ("O‘zbekiston Respublikasi Konstitutsiyasi", "Konstitutsiyaviy tuzum asoslari va asosiy tamoyillar."),
            ("Inson va fuqarolarning asosiy huquqlari", "Shaxsiy, siyosiy, iqtisodiy va ijtimoiy huquqlar."),
            ("Fuqarolik va mehnat huquqi asoslari", "Shartnomalar, ish vaqti va huquqiy javobgarlik."),
        ],
        "questions": [
            (
                "O‘zbekiston Respublikasining Konstitutsiyasi qachon qabul qilingan?",
                "1992-yil 8-dekabrda qabul qilingan.",
                [("A", "1991-yil 1-sentabr", False), ("B", "1992-yil 8-dekabr", True), ("C", "1993-yil 2-iyul", False), ("D", "1995-yil 1-yanvar", False)],
            ),
            (
                "O‘zbekistonda oliy yuridik kuchga ega asosiy qonun qaysi?",
                "Konstitutsiya eng oliy yuridik kuchga ega hujjatdir.",
                [("A", "Fuqarolik kodeksi", False), ("B", "Konstitutsiya", True), ("C", "Mehnat kodeksi", False), ("D", "Vazirlar qarori", False)],
            ),
            (
                "Davlat hokimiyati nechta tarmoqqa bo‘linadi?",
                "Qonun chiqaruvchi, ijro etuvchi va sud hokimiyati — 3 tarmoq.",
                [("A", "2 ta", False), ("B", "3 ta", True), ("C", "4 ta", False), ("D", "5 ta", False)],
            ),
            (
                "O‘zbekiston Respublikasi fuqarolari necha yoshdan saylovlarda ovoz berish huquqiga ega?",
                "Konstitutsiyaga muvofiq 18 yoshga to‘lgan fuqarolar saylash huquqiga ega.",
                [("A", "16 yoshdan", False), ("B", "18 yoshdan", True), ("C", "21 yoshdan", False), ("D", "25 yoshdan", False)],
            ),
        ],
    },
]


async def seed_database(session: AsyncSession) -> None:
    await ensure_default_admin(session)

    for idx, item in enumerate(SEED_SUBJECTS, start=1):
        subj_slug = slugify_uz(item["name"])
        subj = (
            await session.execute(select(Subject).where(Subject.slug == subj_slug))
        ).scalar_one_or_none()
        if subj is None:
            subj = Subject(
                name=item["name"],
                slug=subj_slug,
                icon=item["icon"],
                description=item["description"],
                sort_order=idx,
                is_active=True,
            )
            session.add(subj)
            await session.flush()

        course_slug = slugify_uz(item["course_title"])
        course = (
            await session.execute(select(Course).where(Course.slug == course_slug))
        ).scalar_one_or_none()
        if course is None:
            course = Course(
                subject_id=subj.id,
                title=item["course_title"],
                slug=course_slug,
                description=item["course_desc"],
                is_free=False,  # User chooses 1 free course themselves; rest are Premium
                sort_order=1,
                is_active=True,
            )
            session.add(course)
            await session.flush()

            for l_idx, (l_title, l_desc) in enumerate(item["lessons"], start=1):
                session.add(
                    Lesson(
                        course_id=course.id,
                        title=l_title,
                        description=l_desc,
                        order_num=l_idx,
                        is_active=True,
                    )
                )

            test = Test(
                course_id=course.id,
                title=f"{item['name']} — Yakuniy nazorat testi",
                description=f"{item['name']} fani bo‘yicha bilimingizni tekshiruvchi test.",
                pass_percentage=60,
                is_active=True,
            )
            session.add(test)
            await session.flush()

            for q_idx, (q_text, q_expl, opts) in enumerate(item["questions"], start=1):
                q = Question(
                    test_id=test.id,
                    question_text=q_text,
                    explanation=q_expl,
                    order_num=q_idx,
                )
                session.add(q)
                await session.flush()
                for label, opt_text, is_corr in opts:
                    session.add(
                        AnswerOption(
                            question_id=q.id,
                            option_label=label,
                            option_text=opt_text,
                            is_correct=is_corr,
                        )
                    )

    await session.commit()
    logger.info("Boshlang'ich 12 ta fan, darsliklar, testlar va admin foydalanuvchi yaratildi.")


async def _run() -> None:
    async with async_session_factory() as session:
        await seed_database(session)


if __name__ == "__main__":
    asyncio.run(_run())
