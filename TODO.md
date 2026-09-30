# TODO 
Zmiany już wdrożone są usuwane z tego pliku. Ślad po zmianach pozostaje w git

---

## Pozycje do zrobienia



## Moduł zarządzający

- [ ] Uporządkować zmianę domyślnego modelu w istniejącej bazie (`app.py`: `seed_default_ai_models`, `get_default_ai_model`). Dodanie `gpt-5.6-luna` z `is_default=1` pozostawia ten sam znacznik przy `gpt-5.4`; wybór po `id ASC` nadal wskazuje starszy model. Zaplanować celowaną migrację lub jawne przełączenie w panelu, zapewniające jeden model domyślny dla pary provider/typ i zachowujące świadome ustawienia użytkownika.
- [ ] Ujednolicić katalog modeli, modele dodawane do bazy i konfigurację środowiska (`models_config.py`: `_build_model_catalog`, `DEFAULT_AI_MODELS`). `gpt-5.6-luna` jest dodawany do bazy, ale bez odpowiednich `OPENAI_MODEL` / `OPENAI_WEB_SEARCH_MODEL` nie występuje w katalogu. Aktualizacja `.env.example` nie zmienia istniejącego `.env`; panel powinien wykrywać rozbieżności i umożliwiać świadome ich rozwiązanie.

### Plan modułu zarządzania projektem i modelami
W planie jest budowa modułu który ma ułatwić zarządzanie dostępnymi w projekcie modelami AI, endpointami API, ewentualnym MCP itp.
Chciałbym docelowo uzywac ten modul w różnych projektach, gdzie taki panel zarzadzania by sie przydal. Panel jest rowojowy. Panel powinien miec wlasny skill ?
