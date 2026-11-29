# Установка на VPS с Linux и systemd

Распакуйте проект в ~/careerassistant под учётной записью, которая будет
запускать бота. Перенесите свои .env и data. Остановите другие экземпляры
бота с тем же токеном, включая старый запуск на VPS и задание Windows,
если оно ещё активно.

~~~bash
cd ~/careerassistant
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
chmod 600 .env
mkdir -p ~/.config/systemd/user
install -m 644 deploy/careerassistant.service deploy/careerassistant-restart.service deploy/careerassistant-restart.timer ~/.config/systemd/user/
sudo loginctl enable-linger "$(id -un)"
systemctl --user daemon-reload
systemctl --user enable --now careerassistant.service careerassistant-restart.timer
systemctl --user restart careerassistant.service
systemctl --user status careerassistant.service
systemctl --user list-timers --all careerassistant-restart.timer
~~~

Linger поддерживает службу после выхода из SSH/SFTP и запускает её при
загрузке VPS. Если sudo недоступен, попросите администратора включить
linger для вашей учётной записи.

Логи процесса: journalctl --user -u careerassistant.service -f

## Панель статистики

В личном чате с ботом аккаунт @melightlands отправляет /my_id.
Впишите это число в ADMIN_TELEGRAM_ID в серверном .env, затем выполните
systemctl --user restart careerassistant.service. Панель открывается через
/admin в личном чате. Доступ проверяется по числовому ID при каждом нажатии.

Журнал собирается после установки. В нём дата, действие, длительность
и факт необработанной ошибки. Содержимое сообщений, параметры поисков,
письма и секреты в журнал действий не копируются. Хранение — 30 дней.
