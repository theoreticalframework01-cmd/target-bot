"""Translations for the bot's user-facing menu and placeholder messages."""

LANGUAGES = ("uz", "ru", "en")
DEFAULT_LANGUAGE = "uz"

LANGUAGE_BUTTONS = {
    "uz": "🇺🇿 O'zbekcha",
    "ru": "🇷🇺 Русский",
    "en": "🇬🇧 English",
}

TRANSLATIONS = {
    "uz": {
        "welcome": (
            "Assalomu alaykum! Target International School botiga xush kelibsiz.\n\n"
            "Siz ushbu bot orqali maktabimizdagi vakant ish o‘rinlari bilan "
            "tanishishingiz va ishga joylashish uchun ariza topshirishingiz mumkin.\n\n"
            "Kerakli bo‘limni tanlang:"
        ),
        "menu_prompt": "👇 Kerakli bo‘limni tanlang:",
        "keyboard_removed": "⬇️ Eski klaviatura yopildi. Tugmalar xabarlar ostida ko‘rsatiladi.",
        "restart_confirmation": "Tugallanmagan joriy anketa arxivlanadi va uning javoblari saqlanadi. Yangi arizani boshidan boshlaysizmi?",
        "restart_confirm": "🔄 Ha, qayta boshlash",
        "restart_cancel": "Bekor qilish",
        "restart_cancelled": "Qayta boshlash bekor qilindi. Joriy anketa saqlanib qoldi.",
        "restart_completed": "Tugallanmagan anketa arxivlandi. Yangi arizani boshidan boshlashingiz mumkin.",
        "restart_no_draft": "Qayta boshlash uchun tugallanmagan anketa topilmadi.",
        "restart_unavailable": "Anketa holatini tekshirib bo‘lmadi. Keyinroq urinib ko‘ring.",
        "restart_invalid": "Bu tasdiqlash tugmasi siz uchun emas.",
        "restart_pending": "Avval qayta boshlashni tasdiqlang yoki bekor qiling.",
        "about": "🏢 Biz haqimizda",
        "branches": "📍 Filiallar",
        "vacancies": "💼 Ish o'rinlari",
        "ai_assistant": "🤖 AI Maslahatchi",
        "my_status": "📋 Mening arizam",
        "my_status_header": "📋 Sizning yuborgan arizalaringiz holati:",
        "my_status_empty": "Sizda hali yuborilgan arizalar yo'q. «💼 Ish o'rinlari» bo'limidan oson ariza topshirishingiz mumkin!",
        "ai_assistant_intro": (
            "🤖 Assalomu alaykum! Men Target International School AI Maslahatchisiman.\n\n"
            "Maktabimiz, filiallarimiz, ochiq ish o'rinlari, talablar yoki ariza topshirish tartibi bo'yicha istalgan savolingizni yozing — darhol javob beraman!\n\n"
            "💡 Masalan:\n"
            "• «Ingliz tili o'qituvchisi uchun qaysi filiallarda vakansiya bor?»\n"
            "• «Amaliyot o'tash uchun nima kerak?»\n"
            "• «Tinchlik filiali qayerda joylashgan?»"
        ),
        "ai_assistant_thinking": "🤖 Target AI javob tayyorlamoqda...",
        "ai_assistant_unavailable": "Kechirasiz, AI Maslahatchi hozir vaqtincha band. Bir ozdan so'ng qayta urinib ko'ring yoki asosiy menyudan foydalaning.",
        "vacancies_reserve_coming_soon": "Bu bo'lim tez orada ishga tushadi.",
        "vacancies_talent_coming_soon": (
            "🌟 Iste'dodlar zaxirasi bo'limi tez orada ishga tushadi. "
            "Tez orada nomzodlar bazasiga qo'shilishingiz mumkin bo'ladi."
        ),
        "vacancies_internship_coming_soon": "Bu bo'lim tez orada ishga tushadi.",
        "vacancies_referral_coming_soon": (
            "🤝 Xodim tavsiya qilish bo'limi tez orada ishga tushadi. "
            "Tez orada maktabimizga mos nomzodni tavsiya qilishingiz mumkin bo'ladi."
        ),
        "back": "⬅️ Orqaga",
        "back_to_main_menu": "⬅️ Asosiy menyu",
        "language": "🌐 Til",
        "choose_language": "Tilni tanlang:",
        "about_content": (
            "Nima uchun ochildik?\n\n"
            "Maktabni ochish g‘oyasi oddiy kuzatuvdan boshlangan: O‘zbekistonda kuchli maktablar bor, ammo ularning aksariyati til yoki matematikaga yo‘naltirilgan. Bola 11 yil o‘qib, imtihonni yaxshi topshiradi — keyin esa hayotda kerak bo‘ladigan ko‘nikmalarni noldan o‘rganishga majbur bo‘ladi.\n\n"
            "Biz boshqa yo‘ldan bordik. Target'da IT va tadbirkorlik oddiy to‘garak emas — dars jadvalining o‘zagi. O‘quvchi maktabdayoq loyiha boshqaradi, marketplace'da savdo qiladi, raqamlar bilan ishlaydi va odamlar oldida gapirishni o‘rganadi.\n\n"
            "Ikkinchi masala — sinf tizimi. Bir sinfda 30 bola bo‘lsa, dars ularning barchasiga bir xil tezlikda o‘tmaydi. Shu sababli biz bolalarni yoshiga emas, bilim darajasiga qarab guruhga joylashtiramiz.\n\n"
            "Asoschi: Behzod Jalilov\n"
            "Target International School asoschisi"
        ),
        "branches_intro": "Kerakli filialni tanlang:",
        "branches_empty": "Hozircha faol filiallar mavjud emas.",
        "branches_unavailable": "Filiallar ro‘yxatini yuklab bo‘lmadi. Keyinroq urinib ko‘ring.",
        "branch_detail": "📍 {name}\n\nManzil: {address}",
        "branch_address_missing": "Ko‘rsatilmagan",
        "branch_location_missing": "Joylashuv koordinatalari mavjud emas.",
        "branch_not_found": "Bu filial endi mavjud emas. Filiallar ro‘yxatini yangilayman.",
        "vacancies_choose_category": "Ish o'rinlari bo'limini tanlang:",
        "vacancies_hot_category": "🔥 Qaynoq ish o'rinlari",
        "vacancies_open_category": "📋 Bo'sh ish o'rinlari",
        "vacancies_talent_category": "🌟 Iste'dodlar zaxirasi",
        "vacancies_internship_category": "🎓 Amaliyot o'tash",
        "vacancies_referral_category": "🤝 Xodim tavsiya qilish",
        "vacancies_not_available": "Bu bo‘lim hozircha mavjud emas.",
        "vacancies_empty": "Hozirda ushbu bo'limda faol ish o'rinlari mavjud emas.",
        "vacancies_unavailable": "Vakansiyalarni yuklab bo‘lmadi. Keyinroq urinib ko‘ring.",
        "vacancy_no_longer_available": "Bu vakansiya endi faol emas.",
        "vacancies_choose": "Vakansiyani tanlang:",
        "vacancy_detail": "💼 {title}\n\n📍 Filial: {branch}\n🏬 Bo‘lim: {department}\n\nTalablar:\n{requirements}\n\nTavsif:\n{description}",
        "vacancy_field_missing": "Ko‘rsatilmagan",
        "vacancy_apply": "📩 Ariza topshirish",
    },
    "ru": {
        "welcome": (
            "Здравствуйте! Добро пожаловать в бот Target International School.\n\n"
            "Здесь вы можете ознакомиться с вакансиями нашей школы и подать "
            "заявку на работу.\n\nВыберите нужный раздел:"
        ),
        "menu_prompt": "👇 Выберите нужный раздел:",
        "keyboard_removed": "⬇️ Старая клавиатура скрыта. Используйте кнопки под сообщениями.",
        "restart_confirmation": "Текущая незавершённая анкета будет архивирована, а ответы сохранены. Начать новую заявку с начала?",
        "restart_confirm": "🔄 Да, начать заново",
        "restart_cancel": "Отмена",
        "restart_cancelled": "Перезапуск отменён. Текущая анкета сохранена.",
        "restart_completed": "Незавершённая анкета архивирована. Вы можете начать новую заявку с начала.",
        "restart_no_draft": "Незавершённая анкета для перезапуска не найдена.",
        "restart_unavailable": "Не удалось проверить состояние анкеты. Попробуйте позже.",
        "restart_invalid": "Эта кнопка подтверждения предназначена не для вас.",
        "restart_pending": "Сначала подтвердите или отмените перезапуск.",
        "about": "🏢 О нас",
        "branches": "📍 Филиалы",
        "vacancies": "💼 Вакансии",
        "ai_assistant": "🤖 AI Консультант",
        "my_status": "📋 Моя заявка",
        "my_status_header": "📋 Статус ваших заявок:",
        "my_status_empty": "У вас пока нет отправленных заявок. Вы можете подать заявку в разделе «💼 Вакансии»!",
        "ai_assistant_intro": (
            "🤖 Здравствуйте! Я AI-консультант Target International School.\n\n"
            "Задайте любой вопрос о нашей школе, филиалах, открытых вакансиях, требованиях или подаче заявки — отвечу сразу!\n\n"
            "💡 Например:\n"
            "• «В каких филиалах есть вакансия учителя английского?»\n"
            "• «Как попасть на стажировку?»\n"
            "• «Где находятся ваши филиалы?»"
        ),
        "ai_assistant_thinking": "🤖 Target AI готовит ответ...",
        "ai_assistant_unavailable": "Извините, AI-консультант сейчас временно занят. Попробуйте чуть позже или воспользуйтесь главным меню.",
        "vacancies_reserve_coming_soon": "Этот раздел скоро заработает.",
        "vacancies_talent_coming_soon": (
            "🌟 Раздел «Резерв талантов» скоро заработает. "
            "Скоро вы сможете присоединиться к базе кандидатов."
        ),
        "vacancies_internship_coming_soon": "Этот раздел скоро заработает.",
        "vacancies_referral_coming_soon": (
            "🤝 Раздел «Рекомендовать сотрудника» скоро заработает. "
            "Скоро вы сможете порекомендовать подходящего кандидата в нашу школу."
        ),
        "back": "⬅️ Назад",
        "back_to_main_menu": "⬅️ Главное меню",
        "language": "🌐 Язык",
        "choose_language": "Выберите язык:",
        "about_content": (
            "Зачем мы открылись?\n\n"
            "Идея создания школы началась с простого наблюдения: в Узбекистане есть сильные школы, но большинство из них сосредоточены на языках или математике. Ребёнок учится 11 лет, хорошо сдаёт экзамены, а затем вынужден с нуля осваивать навыки, необходимые в реальной жизни.\n\n"
            "Мы выбрали другой путь. В Target IT и предпринимательство — не просто кружки, а основа учебного расписания. Уже в школе ученики управляют проектами, продают товары на маркетплейсах, работают с цифрами и учатся выступать перед людьми.\n\n"
            "Вторая проблема — система классов. Если в классе 30 учеников, урок не может идти в одинаковом темпе для всех. Поэтому мы распределяем учеников по уровню знаний, а не по возрасту.\n\n"
            "Основатель: Бехзод Джалилов\n"
            "Основатель Target International School"
        ),
        "branches_intro": "Выберите филиал:",
        "branches_empty": "Активных филиалов пока нет.",
        "branches_unavailable": "Не удалось загрузить список филиалов. Попробуйте позже.",
        "branch_detail": "📍 {name}\n\nАдрес: {address}",
        "branch_address_missing": "Не указан",
        "branch_location_missing": "Координаты местоположения недоступны.",
        "branch_not_found": "Этот филиал больше недоступен. Обновляю список филиалов.",
        "vacancies_choose_category": "Выберите раздел вакансий:",
        "vacancies_hot_category": "🔥 Горячие вакансии",
        "vacancies_open_category": "📋 Свободные вакансии",
        "vacancies_talent_category": "🌟 Резерв талантов",
        "vacancies_internship_category": "🎓 Стажировка",
        "vacancies_referral_category": "🤝 Рекомендовать сотрудника",
        "vacancies_not_available": "Этот раздел пока недоступен.",
        "vacancies_empty": "Сейчас в этом разделе нет активных вакансий.",
        "vacancies_unavailable": "Не удалось загрузить вакансии. Попробуйте позже.",
        "vacancy_no_longer_available": "Эта вакансия больше не активна.",
        "vacancies_choose": "Выберите вакансию:",
        "vacancy_detail": "💼 {title}\n\n📍 Филиал: {branch}\n🏬 Отдел: {department}\n\nТребования:\n{requirements}\n\nОписание:\n{description}",
        "vacancy_field_missing": "Не указано",
        "vacancy_apply": "📩 Подать заявку",
    },
    "en": {
        "welcome": (
            "Hello! Welcome to the Target International School bot.\n\n"
            "Here you can browse our school's vacancies and apply for a job.\n\n"
            "Please choose a section:"
        ),
        "menu_prompt": "👇 Choose a section:",
        "keyboard_removed": "⬇️ The old keyboard has been hidden. Use the buttons below the messages.",
        "restart_confirmation": "Your current unfinished application will be archived and its answers preserved. Start a new application from the beginning?",
        "restart_confirm": "🔄 Yes, restart",
        "restart_cancel": "Cancel",
        "restart_cancelled": "Restart cancelled. Your current application has been preserved.",
        "restart_completed": "The unfinished application was archived. You can start a new one from the beginning.",
        "restart_no_draft": "No unfinished application was found to restart.",
        "restart_unavailable": "Could not check the application state. Please try again later.",
        "restart_invalid": "This confirmation button is not for you.",
        "restart_pending": "Please confirm or cancel the restart first.",
        "about": "🏢 About us",
        "branches": "📍 Branches",
        "vacancies": "💼 Vacancies",
        "ai_assistant": "🤖 AI Assistant",
        "my_status": "📋 My Application",
        "my_status_header": "📋 Your application status:",
        "my_status_empty": "You haven't submitted any applications yet. Open «💼 Vacancies» to apply!",
        "ai_assistant_intro": (
            "🤖 Hello! I am the Target International School AI Assistant.\n\n"
            "Ask me anything about our school, branches, open vacancies, requirements, or how to apply — I'll reply right away!\n\n"
            "💡 For example:\n"
            "• \"Which branches have open English teacher roles?\"\n"
            "• \"How can I apply for an internship?\"\n"
            "• \"Where are your branches located?\""
        ),
        "ai_assistant_thinking": "🤖 Target AI is preparing an answer...",
        "ai_assistant_unavailable": "Sorry, the AI Assistant is temporarily busy. Please try again in a moment or use the main menu.",
        "vacancies_reserve_coming_soon": "This section will be available soon.",
        "vacancies_talent_coming_soon": (
            "🌟 The Talent Pool section will be available soon. "
            "You will soon be able to join our candidate database."
        ),
        "vacancies_internship_coming_soon": "This section will be available soon.",
        "vacancies_referral_coming_soon": (
            "🤝 The Employee Referral section will be available soon. "
            "You will soon be able to recommend a suitable candidate for our school."
        ),
        "back": "⬅️ Back",
        "back_to_main_menu": "⬅️ Main menu",
        "language": "🌐 Language",
        "choose_language": "Choose a language:",
        "about_content": (
            "Why did we open?\n\n"
            "The idea of opening our school started with a simple observation: Uzbekistan has strong schools, but most focus mainly on languages or mathematics. A child studies for 11 years and passes exams successfully, but then has to learn real-life skills from scratch.\n\n"
            "We chose a different path. At Target, IT and entrepreneurship are not just extracurricular activities — they are at the core of the curriculum. Students manage projects, sell products on marketplaces, work with numbers, and learn to speak in front of people.\n\n"
            "The second challenge is the traditional classroom system. When there are 30 students in one class, lessons cannot move at the same pace for everyone. That is why we group students according to their knowledge level, not their age.\n\n"
            "Founder: Behzod Jalilov\n"
            "Founder of Target International School"
        ),
        "branches_intro": "Choose a branch:",
        "branches_empty": "There are no active branches yet.",
        "branches_unavailable": "Could not load the branch list. Please try again later.",
        "branch_detail": "📍 {name}\n\nAddress: {address}",
        "branch_address_missing": "Not provided",
        "branch_location_missing": "Location coordinates are not available.",
        "branch_not_found": "This branch is no longer available. Refreshing the branch list.",
        "vacancies_choose_category": "Choose a vacancy section:",
        "vacancies_hot_category": "🔥 Hot vacancies",
        "vacancies_open_category": "📋 Open vacancies",
        "vacancies_talent_category": "🌟 Talent pool",
        "vacancies_internship_category": "🎓 Internship",
        "vacancies_referral_category": "🤝 Refer an employee",
        "vacancies_not_available": "This section is not available yet.",
        "vacancies_empty": "There are no active vacancies in this section at the moment.",
        "vacancies_unavailable": "Could not load vacancies. Please try again later.",
        "vacancy_no_longer_available": "This vacancy is no longer active.",
        "vacancies_choose": "Choose a vacancy:",
        "vacancy_detail": "💼 {title}\n\n📍 Branch: {branch}\n🏬 Department: {department}\n\nRequirements:\n{requirements}\n\nDescription:\n{description}",
        "vacancy_field_missing": "Not specified",
        "vacancy_apply": "📩 Apply",
    },
}


APPLICATION_TRANSLATIONS = {
    "uz": {
        "general_name": "Ism-familiyangizni kiriting:", "general_phone": "Telefon raqamingizni yuboring:",
        "general_education": "Ma’lumotingiz yoki ta’lim yo‘nalishingiz:", "general_motivation": "Nima uchun ushbu vakansiyaga topshiryapsiz?",
        "app_question_progress": "Savol {current}/{total}", "app_skip": "⏭ O‘tkazib yuborish", "app_cancel": "❌ Arizani bekor qilish",
        "app_back_question": "⬅️ Orqaga", "app_yes": "Ha", "app_no": "Yo'q", "app_done_choices": "✅ Davom etish",
        "app_summary_title": "📋 Ariza xulosasi — {vacancy}", "app_skipped": "O‘tkazib yuborildi", "app_confirm": "✅ Tasdiqlash va yuborish",
        "app_edit_last": "⬅️ Oxirgi savolga qaytish", "app_confirm_prompt": "Ma’lumotlarni tekshirib, arizani yuboring.",
        "app_submitted": "✅ Arizangiz muvaffaqiyatli yuborildi. Rahmat!", "app_required": "Bu savol majburiy. Javob bering yoki oldingi savolga qayting.",
        "app_invalid": "Javob formati noto‘g‘ri. Qayta kiriting yoki kerakli faylni yuboring.", "app_resumed": "Saqlangan arizangizni davom ettiramiz.",
        "app_other_draft": "Sizda boshqa vakansiya uchun saqlangan ariza bor. O‘sha arizani davom ettiramiz.", "app_cancelled": "Ariza bekor qilindi.",
        "app_unavailable": "Ariza formasini hozir ochib bo‘lmadi. Iltimos, keyinroq urinib ko‘ring.",
        "app_branches_unavailable": "Ariza uchun faol filiallar topilmadi. Iltimos, keyinroq urinib ko‘ring.",
        "app_stale_question": "Bu tugma avvalgi savolga tegishli. Joriy savolga javob bering.",
        "app_edit_answers": "✏️ Javoblarni tahrirlash",
        "app_offer_read": "📄 Ommaviy oferta bilan tanishib chiqing",
        "app_offer_accept": "✅ Ha, qabul qilaman",
        "app_offer_decline": "❌ Yo'q, qabul qilmayman",
        "app_offer_required": "Ariza topshirish uchun ommaviy oferta shartlarini qabul qilishingiz kerak.",
        "app_invalid_goals": "Iltimos, raqamlar bilan kamida 3 ta, ko'pi bilan 6 ta aniq natija yozing (har bir natijani alohida qatorda yozing).",
        "app_invalid_certificate_file": "Iltimos, sertifikatni rasm (photo), rasm fayli (JPG/PNG/WEBP) yoki PDF hujjat ko'rinishida yuboring.",
        "app_done_upload": "✅ Tayyor",
        "app_no_certificates": "Sertifikat mavjud emas",
        "app_education_level_question": "Ta'lim darajangiz:",
        "app_edu_level_secondary": "O'rta",
        "app_edu_level_special_secondary": "O'rta maxsus",
        "app_edu_level_bachelor": "Bakalavr",
        "app_edu_level_master": "Magistr",
        "app_edu_level_doctorate": "Doktorantura",
        "app_edu_level_other": "Boshqa",
        "app_graduation_year_question": "Qaysi yilda bitirgansiz?",
        "app_graduation_not_completed": "Hali tugatmaganman",
        "app_send_phone": "📱 Telefon raqamni yuborish",
        "app_phone_prompt": "Telefon raqamingizni xalqaro kod bilan yozing. Masalan: +998 90 123 45 67.",
        "app_photo_prompt": "Jilvali va aniq suratni yuboring.",
        "app_invalid_photo_file": "Iltimos, suratni Telegram photo yoki JPEG/PNG rasm fayli sifatida yuboring. PDF hujjatlar bu savolda qabul qilinmaydi.",
        "app_video_prompt": "Taxminan 1 daqiqalik tanishtiruv videosini yuboring.",
        "app_file_prompt": "Kerakli faylni yuboring.",
        "app_invalid_choice": "Iltimos, ro‘yxatdan bitta javobni tanlang.",
        "app_invalid_phone": "Telefon raqam to‘liq emas yoki noto‘g‘ri formatda. Masalan: +998 90 123 45 67",
        "app_question_location": "📍 Telegram orqali joylashuvingizni yuboring.",
        "app_share_location": "📍 Joylashuvimni yuborish",
        "app_location_required": "Iltimos, Telegramdagi «📍 Joylashuvimni yuborish» tugmasi orqali joylashuvingizni yuboring.",
        "app_invalid_date": "Sana DD.MM.YYYY yoki YYYY-MM-DD formatida bo‘lsin.",
        "app_internship_intro": (
            "🎓 Amaliyot dasturiga ariza topshirish.\n\n"
            "Avval filialni, so‘ng amaliyot yo‘nalishini tanlang. "
            "Keyin ism-familiya, ta’lim, til bilish darajasi, aloqa ma’lumotlari, "
            "sertifikatlar, motivatsiya xati, rasm va "
            "1 daqiqagacha bo‘lgan tanishtiruv videosini yuboring.\n\n"
            "Ariza yakunida barcha ma’lumotlarni tekshirib, alohida tasdiqlaysiz."
        ),
        "app_internship_branch_prompt": "Amaliyot o‘tish uchun filialni tanlang:",
        "app_internship_direction_prompt": "Amaliyot yo‘nalishini tanlang:",
        "app_internship_education_and_faculty": "🏫 To‘liq universitet yoki kollej nomi va fakultetingizni kiriting.",
        "app_internship_no_branches": "Hozircha amaliyot uchun faol filiallar mavjud emas.",
        "app_internship_no_directions": "Bu filialda amaliyot yo‘nalishlari mavjud emas.",
        "app_internship_branches_unavailable": "Filiallar ro‘yxatini yuklab bo‘lmadi. Keyinroq urinib ko‘ring.",
        "app_internship_directions_unavailable": "Amaliyot yo‘nalishlarini yuklab bo‘lmadi. Keyinroq urinib ko‘ring.",
        "app_internship_invalid_dates": "Amaliyot sanalari noto‘g‘ri. Masalan: 15.06.2026 - 15.08.2026. Boshlanish sanasi tugash sanasidan keyin bo‘lmasin.",
        "app_internship_invalid_motivation": (
            "Motivatsion xat bo‘sh bo‘lmasligi kerak."
        ),
        "app_referral_intro": "🤝 Xodim tavsiya qilish arizasini to‘ldiring.",
        "app_referral_recommender_name": "👤 Tavsiya qiluvchi shaxsning F.I.Sh.?",
        "app_referral_recommender_phone": "📱 Tavsiya qiluvchi shaxsning telefon raqami?",
        "app_referral_recommender_employee": "🏫 Siz Target Schoolda ishlaysizmi?",
        "app_referral_recommender_branch": "📍 Ishlaydigan filialingizni tanlang.",
        "app_referral_recommender_position": "💼 Lavozimingizni kiriting.",
        "app_referral_candidate_name": "👤 Tavsiya qilinayotgan nomzodning F.I.Sh.?",
        "app_referral_candidate_phone": "📱 Nomzodning telefon raqami?",
        "app_referral_candidate_branch": "📍 Nomzodning afzal ko‘rgan filialini tanlang.",
        "app_referral_recommended_position": "💼 Tavsiya qilinayotgan lavozimni tanlang.",
        "app_referral_reason": "✍️ Nima uchun bu shaxsni tavsiya qilasiz? (Qisqacha yozing)",
        "app_referral_candidate_consent": "📞 Nomzod telefon orqali bog‘lanishga rozimi?",
        "app_referral_reason_required": "Iltimos, tavsiya sababini qisqacha yozing.",
        "talent_joining_time": "Qachon ishga kirishni xohlaysiz?",
        "talent_join_1_2": "1–2 oy ichida",
        "talent_join_2_4": "2–4 oy ichida",
        "talent_join_4_6": "4–6 oy ichida",
        "talent_join_next_year": "Keyingi o‘quv yilidan",
        "talent_branch": "📍 Filialni tanlang.",
        "talent_department": "🏢 Bo‘limni tanlang.",
        "talent_position": "💼 Lavozim yoki yo‘nalishni tanlang.",
        "talent_name": "👤 Ism va familiyangizni kiriting.",
        "talent_birth_date": "🎂 Tug‘ilgan sanangizni kiriting.\nFormat: DD.MM.YYYY\nMisol: 15.08.2000",
        "talent_phone": "📱 Bog‘lanish uchun telefon raqamingizni yuboring.\nMasalan: +998 90 123 45 67.",
        "talent_telegram": "✏️ Telegram username'ingizni kiriting.\nMisol: @username",
        "talent_education_institution": "🏫 Ta’lim muassasangiz nomi va darajangizni kiriting.",
        "talent_specialization": "🎓 Mutaxassisligingiz yoki ta’lim yo‘nalishingizni kiriting.",
        "talent_skills": "🛠 Asosiy kasbiy va kompyuter ko‘nikmalaringizni yozing.",
        "talent_uzbek": "🇺🇿 O‘zbek tilini bilish darajangizni tanlang.",
        "talent_russian": "🇷🇺 Rus tilini bilish darajangizni tanlang.",
        "talent_english": "🇬🇧 Ingliz tilini bilish darajangizni tanlang.",
        "talent_lang_cannot": "Bilmayman",
        "talent_lang_beginner": "Boshlang‘ich",
        "talent_lang_intermediate": "O‘rta",
        "talent_lang_advanced": "Yuqori",
        "talent_lang_native": "Ona tili darajasida",
        "talent_experience": "💼 Ish tajribangiz haqida qisqacha yozing (tashkilot, lavozim, davr; tajriba bo‘lmasa, «Tajriba yo‘q» deb yozing).",
        "talent_certificates": "📎 Kasbiy yoki til sertifikatlaringizni yuklang (IELTS, CEFR, diplom va h.k., ixtiyoriy).",
        "talent_motivation": "✍️ Nima uchun kelajakda Target International School jamoasiga qo‘shilmoqchisiz?",
        "talent_documents": "📄 Rezyume (CV) yoki qo‘shimcha hujjatlaringizni yuklang (PDF/DOCX, ixtiyoriy).",
        "talent_learned_about": "Bu vakansiya haqida qayerdan bildingiz?",
        "talent_source_telegram_channel": "Telegram kanalidan",
        "talent_source_telegram_bot": "Telegram botidan",
        "talent_source_instagram": "Instagram’dan",
        "talent_source_facebook": "Facebook’dan",
        "talent_source_employee": "Target School xodimidan",
        "talent_source_acquaintances": "Tanishlarim orqali",
        "talent_source_other": "Boshqa manbadan",
        "app_internship_invalid_username": "Telegram username @ belgisi bilan, 5–32 harf, raqam yoki _ belgilaridan iborat bo‘lsin.",
        "app_internship_invalid_name": "Ism va familiyangizni to‘liq va aniq kiriting.",
        "app_internship_invalid_text": "Maydon bo‘sh yoki ma’nosiz bo‘lmasin. Aniq ma’lumot kiriting.",
        "app_internship_video_too_long": "Tanishtiruv videosi 1 daqiqadan uzun bo‘lmasin.",
        "app_internship_invalid_video": "Iltimos, 1 daqiqagacha bo‘lgan Telegram videoxabar yoki video yuboring.",
        "app_invalid_media": "Bu savol uchun yuborilgan fayl turi mos emas.",
        "app_media_too_large": "Fayl ruxsat etilgan hajmdan katta.",
        "app_media_storage_error": "Faylni xavfsiz saqlab bo‘lmadi. Iltimos, qayta yuboring.",
        "app_main_menu": "🏠 Asosiy menyu",
        "app_share_contact": "📱 Telefon raqamimni yuborish",
        "app_continue_draft": "✅ Mavjud arizani davom ettirish",
        "app_to_summary": "📋 Xulosaga o‘tish",
        "app_draft_conflict": "Boshqa vakansiya uchun saqlangan ariza mavjud. Uni davom ettiring; mavjud ariza boshqa vakansiya bo‘yicha almashtirilmaydi.",
        "app_questionnaire_updated_restart": "⚠️ Anketa savollari yangilandi. Avvalgi ma'lumotlaringiz saqlab qolindi, davom etish uchun arizani boshidan boshlang.",
        "app_education_mode_question": "Ta'lim shaklingizni tanlang:",
        "app_edu_full_time": "🎓 Kunduzgi",
        "app_edu_part_time": "📚 Sirtqi",
        "app_edu_evening": "🌙 Kechki",
        "app_edu_special_part_time": "📝 Maxsus sirtqi",
        "app_edu_remote": "💻 Masofaviy",
    },
    "ru": {
        "general_name": "Введите имя и фамилию:", "general_phone": "Отправьте номер телефона:", "general_education": "Ваше образование или направление обучения:", "general_motivation": "Почему вы подаёте заявку на эту вакансию?",
        "app_question_progress": "Вопрос {current}/{total}", "app_skip": "⏭ Пропустить", "app_cancel": "❌ Отменить заявку",         "app_back_question": "⬅️ Назад", "app_yes": "Да", "app_no": "Нет", "app_done_choices": "✅ Продолжить",
        "app_summary_title": "📋 Заявка — {vacancy}", "app_skipped": "Пропущено", "app_confirm": "✅ Подтвердить и отправить", "app_edit_last": "⬅️ К последнему вопросу", "app_confirm_prompt": "Проверьте данные и отправьте заявку.", "app_submitted": "✅ Ваша заявка успешно отправлена. Спасибо!", "app_required": "Это обязательный вопрос. Ответьте или вернитесь назад.", "app_invalid": "Неверный формат. Повторите ответ или отправьте нужный файл.", "app_resumed": "Продолжаем вашу сохранённую заявку.", "app_other_draft": "У вас есть сохранённая заявка на другую вакансию. Продолжаем её.", "app_cancelled": "Заявка отменена.", "app_unavailable": "Не удалось открыть форму заявки. Попробуйте позже.", "app_branches_unavailable": "Для заявки нет активных филиалов. Попробуйте позже.", "app_stale_question": "Эта кнопка относится к предыдущему вопросу. Ответьте на текущий вопрос.",
        "app_edit_answers": "✏️ Изменить ответы",
        "app_offer_read": "📄 Ознакомиться с публичной офертой",
        "app_offer_accept": "✅ Да, принимаю",
        "app_offer_decline": "❌ Нет, не принимаю",
        "app_offer_required": "Для подачи заявки необходимо принять условия публичной оферты.",
        "app_invalid_goals": "Пожалуйста, укажите от 3 до 6 конкретных результатов с цифрами (каждый результат с новой строки).",
        "app_invalid_certificate_file": "Пожалуйста, отправьте сертификат в виде фото, файла изображения (JPG/PNG/WEBP) или PDF-документа.",
        "app_done_upload": "✅ Готово",
        "app_no_certificates": "Сертификата нет",
        "app_education_level_question": "Уровень образования:",
        "app_edu_level_secondary": "Среднее",
        "app_edu_level_special_secondary": "Среднее специальное",
        "app_edu_level_bachelor": "Бакалавр",
        "app_edu_level_master": "Магистр",
        "app_edu_level_doctorate": "Докторантура",
        "app_edu_level_other": "Другое",
        "app_graduation_year_question": "В каком году вы окончили?",
        "app_graduation_not_completed": "Ещё не окончил(-а)",
        "app_send_phone": "📱 Отправить номер телефона",
        "app_phone_prompt": "Введите номер телефона с международным кодом. Например: +998 90 123 45 67.",
        "app_photo_prompt": "Отправьте чёткое фото в хорошем качестве.",
        "app_invalid_photo_file": "Пожалуйста, отправьте фото как Telegram-фото или изображение JPEG/PNG. PDF-документы для этого вопроса не принимаются.",
        "app_video_prompt": "Отправьте ознакомительное видео продолжительностью около 1 минуты.",
        "app_file_prompt": "Отправьте требуемый файл.",
        "app_invalid_choice": "Пожалуйста, выберите один из предложенных вариантов.",
        "app_invalid_phone": "Номер телефона неполный или указан неверно. Например: +998 90 123 45 67",
        "app_invalid_date": "Укажите дату в формате DD.MM.YYYY или YYYY-MM-DD.",
        "app_invalid_media": "Тип отправленного файла не подходит для этого вопроса.",
        "app_media_too_large": "Размер файла превышает допустимый.",
        "app_media_storage_error": "Не удалось безопасно сохранить файл. Пожалуйста, отправьте его ещё раз.",
        "app_main_menu": "🏠 Главное меню",
        "app_share_contact": "📱 Отправить номер телефона",
        "app_continue_draft": "✅ Продолжить сохранённую заявку",
        "app_to_summary": "📋 Перейти к сводке",
        "app_draft_conflict": "Есть сохранённая заявка на другую вакансию. Продолжите её: существующая заявка не будет заменена другой вакансией.",
        "app_questionnaire_updated_restart": "⚠️ Вопросы анкеты обновлены. Ваши прежние данные сохранены, пожалуйста, начните заполнение заявки заново.",
        "app_education_mode_question": "Выберите форму обучения:",
        "app_question_location": "📍 Отправьте ваше местоположение через Telegram.",
        "app_share_location": "📍 Отправить моё местоположение",
        "app_location_required": "Пожалуйста, отправьте местоположение кнопкой «📍 Отправить моё местоположение» в Telegram.",
        "app_edu_full_time": "🎓 Очное",
        "app_edu_part_time": "📚 Заочное",
        "app_edu_evening": "🌙 Вечернее",
        "app_edu_special_part_time": "📝 Специальное заочное",
        "app_edu_remote": "💻 Дистанционное",
    },
    "en": {
        "general_name": "Enter your full name:", "general_phone": "Send your phone number:", "general_education": "Your education or field of study:", "general_motivation": "Why are you applying for this vacancy?",
        "app_question_progress": "Question {current}/{total}", "app_skip": "⏭ Skip", "app_cancel": "❌ Cancel application",         "app_back_question": "⬅️ Back", "app_yes": "Yes", "app_no": "No", "app_done_choices": "✅ Continue",
        "app_summary_title": "📋 Application summary — {vacancy}", "app_skipped": "Skipped", "app_confirm": "✅ Confirm and submit", "app_edit_last": "⬅️ Return to last question", "app_confirm_prompt": "Review your answers and submit the application.", "app_submitted": "✅ Your application was submitted successfully. Thank you!", "app_required": "This question is required. Answer it or go back.", "app_invalid": "Invalid format. Try again or send the requested file.", "app_resumed": "Resuming your saved application.", "app_other_draft": "You have a saved application for another vacancy. Resuming it now.", "app_cancelled": "Application cancelled.", "app_unavailable": "The application form could not be opened. Please try again later.", "app_branches_unavailable": "There are no active branches for this application. Please try again later.", "app_stale_question": "This button belongs to a previous question. Answer the current question instead.",
        "app_edit_answers": "✏️ Edit answers",
        "app_offer_read": "📄 Read the public offer",
        "app_offer_accept": "✅ Yes, I accept",
        "app_offer_decline": "❌ No, I do not accept",
        "app_offer_required": "You must accept the public offer terms to submit an application.",
        "app_invalid_goals": "Please enter between 3 and 6 measurable results with numbers (one result per line).",
        "app_invalid_certificate_file": "Please upload the certificate as a photo, an image file (JPG/PNG/WEBP), or a PDF document.",
        "app_done_upload": "✅ Done",
        "app_no_certificates": "No certificate",
        "app_education_level_question": "Your education level:",
        "app_edu_level_secondary": "Secondary",
        "app_edu_level_special_secondary": "Special secondary",
        "app_edu_level_bachelor": "Bachelor",
        "app_edu_level_master": "Master",
        "app_edu_level_doctorate": "Doctorate",
        "app_edu_level_other": "Other",
        "app_graduation_year_question": "Which year did you graduate?",
        "app_graduation_not_completed": "Not completed yet",
        "app_send_phone": "📱 Send phone number",
        "app_phone_prompt": "Type your phone number with the country code. For example: +998 90 123 45 67.",
        "app_photo_prompt": "Send a clear, well-lit photo.",
        "app_invalid_photo_file": "Please send a photo as a Telegram photo or JPEG/PNG image. PDF documents are not accepted for this question.",
        "app_video_prompt": "Send an introductory video of about 1 minute.",
        "app_file_prompt": "Send the required file.",
        "app_invalid_choice": "Please choose one of the listed answers.",
        "app_invalid_phone": "The phone number is incomplete or invalid. Example: +998 90 123 45 67",
        "app_invalid_date": "Use DD.MM.YYYY or YYYY-MM-DD.",
        "app_invalid_media": "The submitted file type does not match this question.",
        "app_media_too_large": "The file exceeds the allowed size.",
        "app_media_storage_error": "The file could not be stored safely. Please send it again.",
        "app_main_menu": "🏠 Main menu",
        "app_share_contact": "📱 Share phone number",
        "app_continue_draft": "✅ Continue saved application",
        "app_to_summary": "📋 Go to summary",
        "app_draft_conflict": "There is a saved application for another vacancy. Continue it: the existing application will not be replaced by another vacancy.",
        "app_questionnaire_updated_restart": "⚠️ The questionnaire has been updated. Your previous data has been preserved; please restart the application form.",
        "app_education_mode_question": "Choose your mode of study:",
        "app_question_location": "📍 Send your location through Telegram.",
        "app_share_location": "📍 Send my location",
        "app_location_required": "Please send your location using the Telegram “📍 Send my location” button.",
        "app_edu_full_time": "🎓 Full-time",
        "app_edu_part_time": "📚 Part-time",
        "app_edu_evening": "🌙 Evening",
        "app_edu_special_part_time": "📝 Special part-time",
        "app_edu_remote": "💻 Remote",
    },
}


QUESTIONNAIRE_TRANSLATIONS = {
    "uz": {
        "app_question_location": "📍 Telegram orqali joylashuvingizni yuboring.",
        "app_question_name": "👤 Ism va familiyangizni kiriting",
        "app_question_birth_date": "🎂 Tug'ilgan sanangizni kiriting.\nFormat: DD.MM.YYYY\nMisol: 15.08.2002",
        "app_question_address": "🏠 Hozirgi yashash manzilingizni kiriting.\nViloyat, tuman/shahar va mahalla nomini yozing.",
        "app_question_phone": "📱 Telefon raqamingizni xalqaro kod bilan yozing.\nMasalan: +998 90 123 45 67.",
        "app_question_telegram": "✏️ Telegram username'ingizni kiriting.\nMisol: @username",
        "app_question_additional_phone": "📞 Qayta bog'lanish uchun qo'shimcha telefon raqam yuboring.\nO'zingiz yoki yaqiningizning telefon raqami.\nMisol: +998xxxxxxxxx",
        "app_question_marital": "💍 Oilaviy holatingizni tanlang.",
        "app_question_student": "🎓 Hozirda talabamisiz?",
        "app_question_education_institution": "🏫 Ta'lim muassasangiz nomi",
        "app_internship_faculty": "🎓 Fakultet yoki ta'lim yo'nalishingizni kiriting.",
        "app_internship_dates_question": "📅 Amaliyot sanalarini kiriting.\nMasalan: 15.06.2026 - 15.08.2026",
        "app_internship_motivation_question": "✍️ Motivatsion xat: nima uchun aynan Target Schoolda amaliyot o'tmoqchisiz va nimalarni o'rganmoqchisiz? (5–7 gap)",
        "app_internship_medical_question": "🩺 Tibbiy ko‘rikdan o‘tganingizni tasdiqlang.",
        "app_question_education_course": "🔢 Nechanchi kursda o'qiysiz?",
        "app_question_specialization": "🧑‍🎓 Mutaxassisligingizni kiriting.",
        "app_question_uzbek": "🇺🇿 O'zbek tilini bilish darajangizni tanlang.",
        "app_question_russian": "🇷🇺 Rus tilini bilish darajangizni tanlang.",
        "app_question_english": "🇬🇧 Ingliz tilini bilish darajangizni tanlang.",
        "app_question_certificates": "📎 Sertifikatlaringizni yuklang:\n\nKasbiy malakangiz, til bilishingiz yoki mutaxassisligingizni tasdiqlovchi sertifikatlaringizni yuklang. Agar bir nechta sertifikatingiz bo'lsa, barchasini yuborishingiz mumkin.",
        "app_question_computer": "💻 Kompyuter savodxonligingiz darajasini tanlang.",
        "app_question_experience": "💼 Ish tajribangiz haqida batafsil ma'lumot bering.\n\nIshlagan tashkilotingiz, lavozimingiz, ishlagan davringiz, asosiy vazifalaringiz va ishdan ketish sababini yozing.\n\nMisol:\n\"Dream Work\" MCHJ, kassir, 2015–2018. Mijozlarga xizmat ko'rsatish va kassani yuritish bilan shug'ullanganman. O'z xohishim bilan ishdan ketganman.",
        "app_question_salary": "💰 Kutilayotgan oylik maoshingizni kiriting (so'mda).",
        "app_question_car": "🚗 Shaxsiy avtomobilingiz bormi?",
        "app_question_criminal": "⚖️ Sudlanganmisiz?",
        "app_question_photo": (
            "🤵  Rasmingizni yuboring. \n"
            "(Telefoningizda selfi qilishingiz mumkin)  \n\n"
            "❗️ Rasmga tushish qoidalari:\n"
            "- ko'krak qafas va undan tepa qismi rasmga olinishi ✅\n"
            "- yuzingiz aniq ko'rinishi shart ✅\n"
            "- rasmlar montaj qilinmagan bo'lishi kerak ✅"
        ),
        "app_question_video": (
            "📹 1 daqiqalik video orqali o‘zingizni tanishtiring!\n\n"
            "❗️ Video yozib olish qoidalari:\n\n"
            "Video davomiyligi 1 daqiqa bo‘lishi kerak ✅\n"
            "-Yuzingiz aniq ko‘rinishi shart ✅\n"
            "-Tahrir qilinmagan (montajsiz) video -bo‘lishi kerak ✅\n"
            "-Ovoz aniq eshitilishi muhim ✅\n\n"
            "⏺️ Quyidagi savollarga aniq va to'liq javob bering:\n\n"
            "- Qanday yutuqlaringiz bor?\n"
            "- Ushbu vakansiyaga qaysi jihatlaringiz mos deb o'ylaysiz?\n"
            "- Qanday tajribangiz bor?\n"
            "- Nima uchun bizning jamoaga qo‘shilishni xohlaysiz?\n\n"
            "🎥 Telegramning video formati (dumaloq video) dan foydalanib, bizga video yuborishingiz mumkin.\n\n"
            "Eslatma: Video tanishtiruv qismi uchun boshqa rasm va audiolar yuborish arizangiz ko'rib chiqish muddatini uzaytiradi."
        ),
        "app_offer_prompt": "📑 Ommaviy oferta shartlarini qabul qilish.\n\nAvval quyidagi havola orqali to'liq matn bilan tanishing, so'ng shartlarni qabul qilishingizni tasdiqlang.",
        "app_uploaded_files_count": "📎 Yuklangan fayllar: {count} ta",
        "app_option_marital_single": "Turmush qurmagan",
        "app_option_marital_married": "Turmush qurgan",
        "app_option_marital_divorced": "Ajrashgan",
        "app_option_language_cannot": "Bilmayman",
        "app_option_language_unknown": "⚪ Bilmayman",
        "app_option_language_advanced": "Yuqori",
        "app_option_language_native": "Ona tili darajasida",
        "app_option_language_beginner": "🟢 Boshlang'ich — oddiy so'z va gaplarni tushunaman.",
        "app_option_language_intermediate": "🟡 O'rta — kundalik mavzularda tushunaman va gaplasha olaman.",
        "app_option_language_proficient": "🔵 Yaxshi — erkin tushunaman va gapiraman.",
        "app_option_computer_beginner": "🟢 Boshlang'ich — kompyuterdan oddiy foydalanishni bilaman.",
        "app_option_computer_intermediate": "🟡 O'rta — Word, Excel, internet va boshqa dasturlardan foydalana olaman.",
        "app_option_computer_proficient": "🔵 Yaxshi — dasturlar bilan erkin ishlayman, muammolarni mustaqil hal qila olaman.",
    },
    "ru": {
        "app_question_name": "👤 Введите имя и фамилию",
        "app_question_birth_date": "🎂 Введите дату рождения.\nФормат: DD.MM.YYYY\nПример: 15.08.2002",
        "app_question_address": "🏠 Укажите ваш текущий адрес проживания.\nНапишите область, район/город и махаллю.",
        "app_question_phone": "📱 Введите номер телефона с международным кодом.\nНапример: +998 90 123 45 67.",
        "app_question_telegram": "✏️ Введите имя пользователя Telegram.\nПример: @username",
        "app_question_additional_phone": "📞 Отправьте дополнительный номер для связи.\nЭто может быть ваш номер или номер близкого человека.\nПример: +998xxxxxxxxx",
        "app_question_marital": "💍 Выберите семейное положение.",
        "app_question_student": "🎓 Вы сейчас учитесь?",
        "app_question_education_institution": "🏫 Укажите название учебного заведения.",
        "app_question_education_course": "🔢 На каком курсе вы учитесь?",
        "app_question_specialization": "🧑‍🎓 Укажите вашу специальность.",
        "app_question_uzbek": "🇺🇿 Выберите уровень владения узбекским языком.",
        "app_question_russian": "🇷🇺 Выберите уровень владения русским языком.",
        "app_question_english": "🇬🇧 Выберите уровень владения английским языком.",
        "app_question_certificates": "📎 Загрузите сертификаты:\n\nЗагрузите сертификаты, подтверждающие вашу профессиональную квалификацию, знание языков или специальность. Если у вас несколько сертификатов, отправьте их все.",
        "app_question_computer": "💻 Выберите уровень компьютерной грамотности.",
        "app_question_experience": "💼 Подробно расскажите о своём опыте работы.\n\nУкажите организацию, должность, период работы, основные обязанности и причину увольнения.\n\nПример:\nООО «Dream Work», кассир, 2015–2018. Обслуживал(а) клиентов и работал(а) с кассой. Уволился(-лась) по собственному желанию.",
        "app_question_salary": "💰 Укажите ожидаемую месячную зарплату (в сумах).",
        "app_question_car": "🚗 У вас есть личный автомобиль?",
        "app_question_criminal": "⚖️ Были ли вы осуждены?",
        "app_question_photo": (
            "🤵  Отправьте вашу фотографию.\n"
            "(Можете сделать селфи на телефон)\n\n"
            "❗️ Правила фотосъёмки:\n"
            "- в кадре должна быть верхняя часть тела (от груди и выше) ✅\n"
            "- лицо должно быть чётко видно ✅\n"
            "- фото не должно быть отредактировано (без монтажа) ✅"
        ),
        "app_question_video": (
            "📹 Представьтесь в 1-минутном видео!\n\n"
            "❗️ Правила записи видео:\n\n"
            "- Длительность видео должна быть около 1 минуты ✅\n"
            "- Лицо должно быть чётко видно ✅\n"
            "- Видео должно быть без монтажа ✅\n"
            "- Голос должен быть чётко слышен ✅\n\n"
            "⏺️ Ответьте подробно на следующие вопросы:\n\n"
            "- Какие у вас есть достижения?\n"
            "- Какие ваши качества подходят для этой вакансии?\n"
            "- Какой у вас опыт работы?\n"
            "- Почему вы хотите присоединиться к нашей команде?\n\n"
            "🎥 Вы можете отправить видео в формате кружка Telegram (видеосообщение).\n\n"
            "Примечание: отправка других фото или аудио вместо видеопрезентации увеличивает срок рассмотрения вашей заявки."
        ),
        "app_question_location": "📍 Отправьте ваше местоположение через Telegram.",
        "app_offer_prompt": "Сначала ознакомьтесь с полным текстом по ссылке ниже, затем подтвердите согласие с условиями.",
        "app_uploaded_files_count": "📎 Загружено файлов: {count}",
        "app_option_marital_single": "Не женат / не замужем",
        "app_option_marital_married": "Женат / замужем",
        "app_option_marital_divorced": "Разведён / разведена",
        "app_option_language_cannot": "Не знаю",
        "app_option_language_unknown": "⚪ Не владею",
        "app_option_language_advanced": "Высокий",
        "app_option_language_native": "Родной",
        "app_option_language_beginner": "🟢 Начальный — понимаю простые слова и предложения.",
        "app_option_language_intermediate": "🟡 Средний — понимаю и поддерживаю разговор на повседневные темы.",
        "app_option_language_proficient": "🔵 Хороший — свободно понимаю речь и говорю.",
        "app_referral_intro": "🤝 Заполните анкету рекомендации сотрудника.",
        "app_referral_recommender_name": "👤 Ф.И.О. рекомендателя?",
        "app_referral_recommender_phone": "📱 Номер телефона рекомендателя?",
        "app_referral_recommender_employee": "🏫 Работаете ли вы в Target School?",
        "app_referral_recommender_branch": "📍 Выберите ваш филиал.",
        "app_referral_recommender_position": "💼 Введите вашу должность.",
        "app_referral_candidate_name": "👤 Ф.И.О. кандидата?",
        "app_referral_candidate_phone": "📱 Номер телефона кандидата?",
        "app_referral_candidate_branch": "📍 Выберите предпочитаемый филиал кандидата.",
        "app_referral_recommended_position": "💼 Выберите должность или направление для рекомендации.",
        "app_referral_reason": "✍️ Почему вы рекомендуете этого человека? (Кратко опишите)",
        "app_referral_candidate_consent": "📞 Согласен ли кандидат на телефонный звонок?",
        "app_referral_reason_required": "Пожалуйста, кратко опишите причину рекомендации.",
        "talent_joining_time": "Когда вы готовы приступить к работе?",
        "talent_join_1_2": "В течение 1–2 месяцев",
        "talent_join_2_4": "В течение 2–4 месяцев",
        "talent_join_4_6": "В течение 4–6 месяцев",
        "talent_join_next_year": "Со следующего учебного года",
        "talent_branch": "📍 Выберите филиал.",
        "talent_department": "🏢 Выберите отдел.",
        "talent_position": "💼 Выберите должность или направление.",
        "talent_name": "👤 Введите имя и фамилию.",
        "talent_birth_date": "🎂 Введите дату рождения.\nФормат: DD.MM.YYYY\nПример: 15.08.2000",
        "talent_phone": "📱 Отправьте номер телефона для связи.\nНапример: +998 90 123 45 67.",
        "talent_telegram": "✏️ Введите имя пользователя Telegram.\nПример: @username",
        "talent_education_institution": "🏫 Укажите учебное заведение и уровень образования.",
        "talent_specialization": "🎓 Укажите вашу специальность или направление обучения.",
        "talent_skills": "🛠 Опишите ваши профессиональные и компьютерные навыки.",
        "talent_uzbek": "🇺🇿 Выберите уровень владения узбекским языком.",
        "talent_russian": "🇷🇺 Выберите уровень владения русским языком.",
        "talent_english": "🇬🇧 Выберите уровень владения английским языком.",
        "talent_lang_cannot": "Не знаю",
        "talent_lang_beginner": "Начальный",
        "talent_lang_intermediate": "Средний",
        "talent_lang_advanced": "Высокий",
        "talent_lang_native": "Родной",
        "talent_experience": "💼 Кратко опишите ваш опыт работы (организация, должность, период; если опыта нет, напишите «Нет опыта»).",
        "talent_certificates": "📎 Загрузите ваши профессиональные или языковые сертификаты (IELTS, CEFR, диплом и т.д., необязательно).",
        "talent_motivation": "✍️ Почему вы хотите присоединиться к команде Target International School в будущем?",
        "talent_documents": "📄 Загрузите резюме (CV) или дополнительные документы (PDF/DOCX, необязательно).",
        "talent_learned_about": "Откуда вы узнали о вакансии?",
        "talent_source_telegram_channel": "Из Telegram-канала",
        "talent_source_telegram_bot": "Из Telegram-бота",
        "talent_source_instagram": "Из Instagram",
        "talent_source_facebook": "Из Facebook",
        "talent_source_employee": "От сотрудника Target School",
        "talent_source_acquaintances": "Через знакомых",
        "talent_source_other": "Из другого источника",
        "app_option_computer_beginner": "🟢 Начальный — умею выполнять простые действия на компьютере.",
        "app_option_computer_intermediate": "🟡 Средний — умею пользоваться Word, Excel, интернетом и другими программами.",
        "app_option_computer_proficient": "🔵 Хороший — уверенно работаю с программами и самостоятельно решаю возникающие проблемы.",
    },
    "en": {
        "app_question_name": "👤 Enter your first and last name",
        "app_question_birth_date": "🎂 Enter your date of birth.\nFormat: DD.MM.YYYY\nExample: 15.08.2002",
        "app_question_address": "🏠 Enter your current residential address.\nInclude your region, district/city, and neighbourhood.",
        "app_question_phone": "📱 Type your phone number with the country code.\nFor example: +998 90 123 45 67.",
        "app_question_telegram": "✏️ Enter your Telegram username.\nExample: @username",
        "app_question_additional_phone": "📞 Send an additional phone number for contacting you.\nThis may be your own number or a relative's.\nExample: +998xxxxxxxxx",
        "app_question_marital": "💍 Select your marital status.",
        "app_question_student": "🎓 Are you currently a student?",
        "app_question_education_institution": "🏫 Enter the name of your educational institution.",
        "app_question_education_course": "🔢 Which year of study are you in?",
        "app_question_specialization": "🧑‍🎓 Enter your field of study.",
        "app_question_uzbek": "🇺🇿 Select your Uzbek language proficiency.",
        "app_question_russian": "🇷🇺 Select your Russian language proficiency.",
        "app_question_english": "🇬🇧 Select your English language proficiency.",
        "app_question_certificates": "📎 Upload your certificates:\n\nUpload certificates confirming your professional qualification, language proficiency, or specialization. If you have several certificates, you may send them all.",
        "app_question_computer": "💻 Select your computer literacy level.",
        "app_question_experience": "💼 Provide detailed information about your work experience.\n\nInclude the organization, role, period of employment, main responsibilities, and reason for leaving.\n\nExample:\nDream Work LLC, cashier, 2015–2018. I served customers and managed the cash register. I left voluntarily.",
        "app_question_salary": "💰 Enter your expected monthly salary (in Uzbekistani soums).",
        "app_question_car": "🚗 Do you own a car?",
        "app_question_criminal": "⚖️ Have you ever been convicted of a crime?",
        "app_question_photo": (
            "🤵  Send your photo.\n"
            "(You can take a selfie on your phone)\n\n"
            "❗️ Photo rules:\n"
            "- chest-up framing ✅\n"
            "- your face must be clearly visible ✅\n"
            "- photo must be unedited (no montage) ✅"
        ),
        "app_question_video": (
            "📹 Introduce yourself in a 1-minute video!\n\n"
            "❗️ Video recording rules:\n\n"
            "- Video duration should be around 1 minute ✅\n"
            "- Your face must be clearly visible ✅\n"
            "- Unedited video (no montage) ✅\n"
            "- Clear audio is important ✅\n\n"
            "⏺️ Please answer the following questions clearly:\n\n"
            "- What achievements do you have?\n"
            "- Which of your strengths fit this vacancy?\n"
            "- What experience do you have?\n"
            "- Why do you want to join our team?\n\n"
            "🎥 You may use Telegram's round video message format.\n\n"
            "Note: sending photos or audio instead of a video introduction will delay the review of your application."
        ),
        "app_question_location": "📍 Send your location through Telegram.",
        "app_offer_prompt": "First, read the full text using the link below, then confirm that you accept its terms.",
        "app_uploaded_files_count": "📎 Files uploaded: {count}",
        "app_option_marital_single": "Single",
        "app_option_marital_married": "Married",
        "app_option_marital_divorced": "Divorced",
        "app_option_language_cannot": "I don't know",
        "app_option_language_unknown": "⚪ Don't know",
        "app_option_language_advanced": "Advanced",
        "app_option_language_native": "Native",
        "app_option_language_beginner": "🟢 Beginner — I understand simple words and sentences.",
        "app_option_language_intermediate": "🟡 Intermediate — I understand and speak about everyday topics.",
        "app_option_language_proficient": "🔵 Proficient — I understand and speak fluently.",
        "app_referral_intro": "🤝 Complete the employee referral questionnaire.",
        "app_referral_recommender_name": "👤 Recommender's full name?",
        "app_referral_recommender_phone": "📱 Recommender's phone number?",
        "app_referral_recommender_employee": "🏫 Do you work at Target School?",
        "app_referral_recommender_branch": "📍 Select your branch.",
        "app_referral_recommender_position": "💼 Enter your position.",
        "app_referral_candidate_name": "👤 Candidate's full name?",
        "app_referral_candidate_phone": "📱 Candidate's phone number?",
        "app_referral_candidate_branch": "📍 Select the candidate's preferred branch.",
        "app_referral_recommended_position": "💼 Select the position or direction for the candidate.",
        "app_referral_reason": "✍️ Why do you recommend this person? (Briefly explain)",
        "app_referral_candidate_consent": "📞 Does the candidate agree to be contacted by phone?",
        "app_referral_reason_required": "Please briefly describe the reason for your recommendation.",
        "talent_joining_time": "When would you like to join?",
        "talent_join_1_2": "Within 1–2 months",
        "talent_join_2_4": "Within 2–4 months",
        "talent_join_4_6": "Within 4–6 months",
        "talent_join_next_year": "From the next academic year",
        "talent_branch": "📍 Select a branch.",
        "talent_department": "🏢 Select a department.",
        "talent_position": "💼 Select a position or subject.",
        "talent_name": "👤 Enter your first and last name.",
        "talent_birth_date": "🎂 Enter your date of birth.\nFormat: DD.MM.YYYY\nExample: 15.08.2000",
        "talent_phone": "📱 Send your contact phone number.\nExample: +998 90 123 45 67.",
        "talent_telegram": "✏️ Enter your Telegram username.\nExample: @username",
        "talent_education_institution": "🏫 Enter your educational institution and degree/level of education.",
        "talent_specialization": "🎓 Enter your specialization or field of study.",
        "talent_skills": "🛠 Describe your professional and computer skills.",
        "talent_uzbek": "🇺🇿 Select your Uzbek language proficiency.",
        "talent_russian": "🇷🇺 Select your Russian language proficiency.",
        "talent_english": "🇬🇧 Select your English language proficiency.",
        "talent_lang_cannot": "I don't know",
        "talent_lang_beginner": "Beginner",
        "talent_lang_intermediate": "Intermediate",
        "talent_lang_advanced": "Advanced",
        "talent_lang_native": "Native",
        "talent_experience": "💼 Briefly describe your work experience (organization, role, period; if none, write «No experience»).",
        "talent_certificates": "📎 Upload your professional or language certificates (IELTS, CEFR, diploma, etc., optional).",
        "talent_motivation": "✍️ Why would you like to join Target International School in the future?",
        "talent_documents": "📄 Upload your CV/resume or supporting documents (PDF/DOCX, optional).",
        "talent_learned_about": "How did you learn about this vacancy?",
        "talent_source_telegram_channel": "From a Telegram channel",
        "talent_source_telegram_bot": "From a Telegram bot",
        "talent_source_instagram": "From Instagram",
        "talent_source_facebook": "From Facebook",
        "talent_source_employee": "From a Target School employee",
        "talent_source_acquaintances": "Through acquaintances",
        "talent_source_other": "From another source",
        "app_option_computer_beginner": "🟢 Beginner — I can perform basic tasks on a computer.",
        "app_option_computer_intermediate": "🟡 Intermediate — I can use Word, Excel, the internet, and other software.",
        "app_option_computer_proficient": "🔵 Proficient — I work confidently with software and solve problems independently.",
    },
}


TALENT_TRANSLATIONS = {
    "uz": {
        "talent_intro": (
            "🎒 Istedodlar zaxirasiga xush kelibsiz!\n"
            "Agar «Bo'sh ish o'rinlari» bo'limida o'zingizga mos vakansiya topa "
            "olmagan bo'lsangiz, lekin baribir Target School jamoasida ishlashni "
            "istasangiz, unda shu yerda anketani to'ldiring.\n"
            "Biz kuchli nomzodlardan iborat iste'dodlar zaxirasini shakllantirib "
            "boramiz va yangi ish o'rinlari ochilganda, avvalo shu ro'yxatdagi "
            "rezyumelarni ko'rib chiqamiz."
        ),
        "talent_joining_time": "Qachon bizning jamoamizning a'zosi bo'lishni xohlaysiz?",
        "talent_department": "Bo'limni tanlang",
        "talent_position": "💼 Qaysi lavozimga hujjat topshiryapsiz?",
        "talent_name": "👤 F.I.Sh. ni kiriting\n(misol: Alisher Karimov)",
        "talent_birth_date": "📅 Tug'ilgan kuningizni ko'rsating\n(masalan, kk.oo.yyyy):",
        "talent_address": "🏠 Yashash manzili (shahar, tuman, ko'cha / kvartal)",
        "talent_phone": "📱 Telefon raqamingizni yuboring (masalan: +998xxxxxxxxx):",
        "talent_telegram": "✏️ Telegram username'ingizni kiriting\nMisol: @username",
        "talent_additional_phone": (
            "Qayta bog'lanish uchun qo'shimcha telefon raqam yuboring "
            "(o'zingiz yoki yaqiningizning telefon raqami)\n"
            "(masalan: +998xxxxxxxxx):"
        ),
        "talent_marital": "Oilaviy ahvolingizni ko'rsating?",
        "talent_student": "Talabamisiz?",
        "talent_education_level": "Eng yuqori ta'lim darajangiz qanday?",
        "talent_specialization": "Ta'lim sohangizni ko'rsating",
        "talent_uzbek": "🇺🇿 O'zbek tilini bilish darajangiz qanaqa?",
        "talent_russian": "🇷🇺 Rus tilini bilish darajangiz qanday?",
        "talent_english": "🇬🇧 Ingliz tilini bilish darajangiz qanday?",
        "talent_computer": "Kompyuter savodxonlik darajangiz?",
        "talent_computer_expert": "Ekspert",
        "talent_ielts_certificate": "Sizda IELTS sertifikati bormi?",
        "talent_sat_gmat_certificate": "Sizda SAT/GMAT sertifikatlari bormi?",
        "talent_certificates": "📎 Mavjud sertifikatlaringizni yuboring.",
        "talent_experience": (
            "Ish tajribangiz qanday?\n"
            "- kompaniya\n"
            "- lavozim\n"
            "- ish davri\n"
            "- ishdan bo'shash sababi\n"
            "Misol: \"Dream Work\" MCHJ, kassir, 2015-2018.(O'z xohishi bilan)\n\n"
            "Iltimos, batafsil yozing"
        ),
        "talent_salary": "💵 Kutilayotgan ish haqi darajasini (so'mda) ko'rsating",
        "talent_car": "Shaxsiy avtomobilingiz bormi?",
        "talent_motivation": (
            "✍️ Nima uchun aynan sizni ishga olishimiz kerak? "
            "Tajribangiz va kuchli tomonlaringiz haqida qisqacha yozib yuboring."
        ),
        "talent_invalid_motivation": (
            "Iltimos, motivatsion xat matnini yuboring."
        ),
        "talent_criminal": "Sudlanganmisiz?",
        "talent_medical_exam": (
            "🩺 Ishga chiqishdan oldin tibbiy ko'rikdan o'tib, tibbiy ma'lumotnoma "
            "taqdim etishga tayyormisiz?"
        ),
        "talent_photo": (
            "🤵  Rasmingizni yuboring. \n"
            "(Telefoningizda selfi qilishingiz mumkin)  \n\n"
            "❗️ Rasmga tushish qoidalari:\n"
            "- ko'krak qafas va undan tepa qismi rasmga olinishi ✅\n"
            "- yuzingiz aniq ko'rinishi shart ✅\n"
            "- rasmlar montaj qilinmagan bo'lishi kerak ✅"
        ),
        "talent_learned_about": "❓ Vakansiya haqida qayerdan bildingiz?",
        "talent_offer_prompt": "Ommaviy oferta bilan tanishib chiqing",
        "talent_offer_read": "Ommaviy oferta bilan tanishib chiqing",
        "talent_offer_accept": "✅ Roziman",
        "talent_confirm_prompt": (
            "✅ Barcha ma'lumotlar to'g'ri to'ldirilganligini tasdiqlaysizmi? ❓\n\n"
            "Tasdiqlash tugmasini bosganingizdan so'ng arizangiz HR jamoamizga "
            "yuboriladi va tez orada siz bilan bog'lanamiz."
        ),
        "talent_no_departments": "Hozircha tanlash uchun faol bo'limlar yo'q.",
        "talent_video_too_long": "Tanishtiruv videosi 1 daqiqadan uzun bo'lmasin.",
    },
    "ru": {
        "talent_intro": (
            "🎒 Добро пожаловать в резерв талантов!\n"
            "Если вы не нашли подходящую вакансию в разделе «Вакансии», но всё же "
            "хотите работать в команде Target School, заполните эту анкету.\n"
            "Мы формируем резерв сильных кандидатов и при появлении новых вакансий "
            "в первую очередь рассматриваем резюме из этого списка."
        ),
        "talent_joining_time": "Когда вы хотите стать частью нашей команды?",
        "talent_department": "Выберите отдел",
        "talent_position": "💼 На какую должность вы подаёте заявку?",
        "talent_name": "👤 Введите Ф.И.О.\n(например: Алексей Смирнов)",
        "talent_birth_date": "📅 Укажите дату рождения\n(например, дд.мм.гггг):",
        "talent_address": "🏠 Адрес проживания (город, район, улица / квартира)",
        "talent_phone": "📱 Отправьте номер телефона (например: +998xxxxxxxxx):",
        "talent_telegram": "✏️ Введите имя пользователя Telegram\nПример: @username",
        "talent_additional_phone": (
            "Отправьте дополнительный номер для связи (ваш номер или номер "
            "близкого человека)\n(например: +998xxxxxxxxx):"
        ),
        "talent_marital": "Укажите семейное положение?",
        "talent_student": "Вы учитесь?",
        "talent_education_level": "Какой у вас самый высокий уровень образования?",
        "talent_specialization": "Укажите область вашего образования",
        "talent_uzbek": "🇺🇿 Какой у вас уровень владения узбекским языком?",
        "talent_russian": "🇷🇺 Какой у вас уровень владения русским языком?",
        "talent_english": "🇬🇧 Какой у вас уровень владения английским языком?",
        "talent_computer": "Какой у вас уровень компьютерной грамотности?",
        "talent_computer_expert": "Эксперт",
        "talent_ielts_certificate": "У вас есть сертификат IELTS?",
        "talent_sat_gmat_certificate": "У вас есть сертификаты SAT/GMAT?",
        "talent_certificates": "📎 Отправьте имеющиеся сертификаты.",
        "talent_experience": (
            "Какой у вас опыт работы?\n"
            "- компания\n"
            "- должность\n"
            "- период работы\n"
            "- причина увольнения\n"
            "Пример: ООО «Dream Work», кассир, 2015–2018 (по собственному желанию)\n\n"
            "Пожалуйста, опишите подробно"
        ),
        "talent_salary": "💵 Укажите ожидаемый уровень заработной платы (в сумах)",
        "talent_car": "У вас есть личный автомобиль?",
        "talent_motivation": (
            "Почему именно вас следует принять на работу? Напишите мотивационное письмо."
        ),
        "talent_invalid_motivation": (
            "Пожалуйста, отправьте текст мотивационного письма."
        ),
        "talent_criminal": "Были ли вы осуждены?",
        "talent_medical_exam": (
            "🩺 Готовы ли вы перед выходом на работу пройти медосмотр и предоставить "
            "медицинскую справку?"
        ),
        "talent_photo": (
            "🤵  Отправьте вашу фотографию.\n"
            "(Можете сделать селфи на телефон)\n\n"
            "❗️ Правила фотосъёмки:\n"
            "- в кадре должна быть верхняя часть тела (от груди и выше) ✅\n"
            "- лицо должно быть чётко видно ✅\n"
            "- фото не должно быть отредактировано (без монтажа) ✅"
        ),
        "talent_learned_about": "❓ Откуда вы узнали о вакансии?",
        "talent_offer_prompt": "Ознакомьтесь с публичной офертой",
        "talent_offer_read": "Ознакомиться с публичной офертой",
        "talent_offer_accept": "✅ Я согласен(-на)",
        "talent_confirm_prompt": (
            "✅ Подтверждаете, что все данные заполнены верно? ❓\n\n"
            "После нажатия кнопки отправки ваша анкета поступит в HR-отдел, "
            "и мы скоро свяжемся с вами."
        ),
        "talent_no_departments": "Сейчас нет активных отделов для выбора.",
        "talent_video_too_long": "Ознакомительное видео не должно быть длиннее 1 минуты.",
    },
    "en": {
        "talent_intro": (
            "🎒 Welcome to the Talent Pool!\n"
            "If you have not found a suitable vacancy in the Vacancies section but "
            "still want to work with the Target School team, please complete this "
            "questionnaire.\n"
            "We build a pool of strong candidates and review these resumes first "
            "when new vacancies become available."
        ),
        "talent_joining_time": "When would you like to become a member of our team?",
        "talent_department": "Select a department",
        "talent_position": "💼 Which position are you applying for?",
        "talent_name": "👤 Enter your full name\n(example: John Carter)",
        "talent_birth_date": "📅 Enter your date of birth\n(for example, DD.MM.YYYY):",
        "talent_address": "🏠 Residential address (city, district, street / apartment)",
        "talent_phone": "📱 Send your phone number (for example: +998xxxxxxxxx):",
        "talent_telegram": "✏️ Enter your Telegram username\nExample: @username",
        "talent_additional_phone": (
            "Send an additional contact number (your number or a relative's number)\n"
            "(for example: +998xxxxxxxxx):"
        ),
        "talent_marital": "What is your marital status?",
        "talent_student": "Are you a student?",
        "talent_education_level": "What is your highest level of education?",
        "talent_specialization": "Enter your field of education",
        "talent_uzbek": "🇺🇿 What is your Uzbek language proficiency?",
        "talent_russian": "🇷🇺 What is your Russian language proficiency?",
        "talent_english": "🇬🇧 What is your English language proficiency?",
        "talent_computer": "What is your computer literacy level?",
        "talent_computer_expert": "Expert",
        "talent_ielts_certificate": "Do you have an IELTS certificate?",
        "talent_sat_gmat_certificate": "Do you have SAT/GMAT certificates?",
        "talent_certificates": "📎 Send the certificates you have.",
        "talent_experience": (
            "What is your work experience?\n"
            "- company\n"
            "- position\n"
            "- employment period\n"
            "- reason for leaving\n"
            "Example: Dream Work LLC, cashier, 2015–2018 (left voluntarily)\n\n"
            "Please provide details"
        ),
        "talent_salary": "💵 Enter your expected salary level (in soums)",
        "talent_car": "Do you have a personal car?",
        "talent_motivation": (
            "Why should we hire you specifically? Write a motivation letter."
        ),
        "talent_invalid_motivation": (
            "Please enter your motivation letter."
        ),
        "talent_criminal": "Have you ever been convicted?",
        "talent_medical_exam": (
            "🩺 Are you willing to undergo a medical examination and provide a "
            "medical certificate before starting work?"
        ),
        "talent_photo": (
            "🤵  Send your photo.\n"
            "(You can take a selfie on your phone)\n\n"
            "❗️ Photo rules:\n"
            "- chest-up framing ✅\n"
            "- your face must be clearly visible ✅\n"
            "- photo must be unedited (no montage) ✅"
        ),
        "talent_learned_about": "❓ How did you learn about this vacancy?",
        "talent_offer_prompt": "Read the public offer",
        "talent_offer_read": "Read the public offer",
        "talent_offer_accept": "✅ I agree",
        "talent_confirm_prompt": (
            "✅ Do you confirm that all information is correct? ❓\n\n"
            "Once submitted, your application will be reviewed by our HR team "
            "and we will contact you shortly."
        ),
        "talent_no_departments": "There are no active departments to choose from right now.",
        "talent_video_too_long": "The introduction video must not be longer than 1 minute.",
    },
}


INTERNSHIP_EXTRA_TRANSLATIONS = {
    "ru": {
        "app_internship_intro": (
            "🎓 Заявка на программу стажировки.\n\n"
            "Сначала выберите филиал, затем отдел и направление стажировки."
        ),
        "app_internship_branch_prompt": "Выберите филиал для прохождения стажировки:",
        "app_internship_direction_prompt": "Выберите направление стажировки:",
        "app_internship_no_branches": "Пока нет активных филиалов для стажировки.",
        "app_internship_branches_unavailable": "Не удалось загрузить список филиалов.",
        "app_internship_directions_unavailable": "Не удалось загрузить направления стажировки.",
        "app_internship_no_directions": "В этом филиале пока нет направлений стажировки.",
        "app_internship_faculty": "🎓 Укажите ваш факультет или направление обучения.",
        "app_internship_education_and_faculty": "🏫 Укажите ваш вуз и факультет / направление обучения.",
        "app_internship_medical_question": "🩺 Подтвердите прохождение медицинского осмотра.",
        "app_education_mode_question": "🎓 Выберите форму обучения:",
        "app_edu_full_time": "🎓 Очная",
        "app_edu_part_time": "📚 Заочная",
        "app_edu_evening": "🌙 Вечерняя",
        "app_edu_special_part_time": "📝 Специальная заочная",
        "app_edu_remote": "💻 Дистанционная",
        "app_internship_dates_question": "📅 Укажите желаемые даты или период стажировки (например: 01.06.2026 - 30.06.2026 или 2 месяца).",
        "app_internship_motivation_question": "✍️ Почему вы хотите пройти стажировку в Target International School?",
        "app_internship_invalid_motivation": "Пожалуйста, напишите мотивационное письмо.",
        "app_internship_invalid_username": "Telegram username должен начинаться с @ и содержать 5–32 латинских символа, цифр или _.",
        "app_internship_invalid_name": "Пожалуйста, укажите имя и фамилию полностью.",
        "app_internship_invalid_text": "Поле не должно быть пустым. Введите понятный текст.",
        "app_internship_invalid_dates": "Укажите даты стажировки (например: 15.06.2026 - 15.08.2026 или 2 месяца).",
        "app_internship_video_too_long": "Ознакомительное видео должно быть не длиннее 1 минуты.",
        "app_internship_invalid_video": "Пожалуйста, отправьте видеосообщение Telegram или видео длительностью до 1 минуты.",
    },
    "en": {
        "app_internship_intro": (
            "🎓 Internship Program Application.\n\n"
            "First select a branch, then a department and internship direction."
        ),
        "app_internship_branch_prompt": "Select a branch for your internship:",
        "app_internship_direction_prompt": "Select an internship direction:",
        "app_internship_no_branches": "There are no active branches for internship right now.",
        "app_internship_branches_unavailable": "Could not load the branch list.",
        "app_internship_directions_unavailable": "Could not load internship directions.",
        "app_internship_no_directions": "No internship directions are available at this branch.",
        "app_internship_faculty": "🎓 Enter your faculty or field of study.",
        "app_internship_education_and_faculty": "🏫 Enter your university and faculty / field of study.",
        "app_internship_medical_question": "🩺 Confirm your medical checkup status.",
        "app_education_mode_question": "🎓 Select your study mode:",
        "app_edu_full_time": "🎓 Full-time",
        "app_edu_part_time": "📚 Part-time",
        "app_edu_evening": "🌙 Evening",
        "app_edu_special_part_time": "📝 Special part-time",
        "app_edu_remote": "💻 Remote",
        "app_internship_dates_question": "📅 Enter your preferred internship dates or duration (e.g. 01.06.2026 - 30.06.2026 or 2 months).",
        "app_internship_motivation_question": "✍️ Why would you like to do an internship at Target International School?",
        "app_internship_invalid_motivation": "Please enter your motivation letter.",
        "app_internship_invalid_username": "Telegram username must start with @ and be 5–32 letters, numbers, or underscores.",
        "app_internship_invalid_name": "Please enter your full first and last name.",
        "app_internship_invalid_text": "This field cannot be empty. Please provide clear information.",
        "app_internship_invalid_dates": "Enter valid internship dates or period (e.g. 15.06.2026 - 15.08.2026 or 2 months).",
        "app_internship_video_too_long": "The introduction video must not be longer than 1 minute.",
        "app_internship_invalid_video": "Please send a Telegram video message or video up to 1 minute long.",
    },
}

for _locale, _messages in APPLICATION_TRANSLATIONS.items():
    TRANSLATIONS[_locale].update(_messages)
for _locale, _messages in QUESTIONNAIRE_TRANSLATIONS.items():
    TRANSLATIONS[_locale].update(_messages)
for _locale, _messages in TALENT_TRANSLATIONS.items():
    TRANSLATIONS[_locale].update(_messages)
for _locale, _messages in INTERNSHIP_EXTRA_TRANSLATIONS.items():
    TRANSLATIONS[_locale].update(_messages)


def translate(language: str, key: str) -> str:
    """Return a translated string, falling back to Uzbek for unknown locales or missing keys."""
    locale_table = TRANSLATIONS.get(language, TRANSLATIONS[DEFAULT_LANGUAGE])
    if key in locale_table:
        return locale_table[key]
    return TRANSLATIONS[DEFAULT_LANGUAGE][key]
