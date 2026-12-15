# Alice x Gemini Skill (FastAPI + Render)

Приватный навык для Яндекс.Алисы, подключающий Google Gemini через официальный SDK `google-genai` (Interactions API).

## Возможности
- **Быстрый ответ под таймаут Алисы:** используется `gemini-3.5-flash-lite` с `thinking_level="minimal"` и жёстким таймаутом `3.8` сек, чтобы Яндекс.Диалоги не обрывали соединение.
- **Память диалога:** передаёт `previous_interaction_id` в рамках одной сессии Алисы.
- **Адаптация под TTS:** вырезает Markdown-разметку и разбивает длинные ответы (>950 символов) с кнопкой/командой `Дальше`.
- **Служебные команды:** `ping` → `pong`, `хватит`/`выход`/`стоп` → завершение сессии.

## Локальный запуск

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:GEMINI_API_KEY="ваш_ключ"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Запуск тестов:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Деплой на Render (быстрый старт)

1. Загрузите папку `alice-gemini-skill` в GitHub-репозиторий.
2. В Render выберите **New + → Blueprint** (или **Web Service**) и подключите репозиторий.
   - Если используете `render.yaml`, Render подхватит настройки автоматически.
   - Если создаёте Web Service вручную:
     - **Build Command:** `pip install -r requirements.txt`
     - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
     - **Health Check Path:** `/health`
3. В разделе **Environment** добавьте переменную `GEMINI_API_KEY` с вашим ключом Gemini API.
4. После деплоя проверьте `https://<ваш-сервис>.onrender.com/health` — должен вернуться `{"status":"ok","model":"gemini-4-hydrogen"}`.

## Настройка приватного навыка в Яндекс.Диалогах

1. Откройте [dialogs.yandex.ru](https://dialogs.yandex.ru) → **Создать навык → Навык в Алисе**.
2. Укажите **Webhook URL**: `https://<ваш-сервис>.onrender.com/alice`.
3. В настройках публикации выберите **Приватный** (виден только на ваших устройствах с тем же Яндекс ID).
4. Нажмите **Тестирование** в консоли Диалогов и отправьте первое сообщение, затем проверьте на колонке или ТВ: *«Алиса, запусти навык <ваше название>»*.
