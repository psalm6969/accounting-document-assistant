# Помощник бухгалтера

Прототип распознаёт позиции на одном входящем скане/PDF напрямую через Gemini API. Приложение не подключается к 1С. Результат нужно проверить вручную.

## Настройка

Создай Gemini API key в Google AI Studio. В корне проекта выполни:

```powershell
Copy-Item .env.example .env
notepad .env
```

В `.env` вставь свой ключ:

```env
GEMINI_API_KEY=твой_ключ
GEMINI_MODEL=gemini-3.5-flash-lite
```

## Запуск

```powershell
python recognize.py .\samples\example.jpg
python recognize.py .\samples\example.pdf
```

Поддерживаются PDF (до 20 страниц), JPG, PNG, WEBP и GIF. PDF преобразуется в изображения локально; затем файл отправляется напрямую в Gemini API. Для PDF установи PyMuPDF: `pip install PyMuPDF`.

Используй только обезличенные образцы, пока работодатель не разрешил отправку рабочих документов внешнему API. Ключ хранится в локальном `.env`, не публикуй его.
