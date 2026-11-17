# kdrport-hd

HD-ресурсы для [KDRPort](https://github.com/petrpopov/kdr): апскейл картинок интерфейса и роликов. Сами файлы лежат в GitHub Releases, в git только скрипты, `packs.json` и этот README.

## Паки

У каждого пака своя версия и свой релиз: новый пак одной игры выходит в новом релизе (например `hd-2027.01`), остальные записи в `packs.json` продолжают ссылаться на прежний. KDRPort Options сравнивает установленную версию с версией пака своей игры и предлагает обновление только тому паку, у которого она выросла.

<!-- packs:begin -->
| Игра | Версия | Релиз | Файл | Размер | Файлов | sha256 |
|---|---|---|---|---|---|---|
| kdr | 2026.11 | `hd-2026.11` | kdrport-hd-kdr-2026.11.tar.zst | 1008 МиБ | 1649 | `32e0109a1b1d26e7…` |
| pc18 | 2026.11 | `hd-2026.11` | kdrport-hd-pc18-2026.11.tar.zst | 694 МиБ | 1052 | `ae62602028efa3cb…` |
| vz | 2026.11 | `hd-2026.11` | kdrport-hd-vz-2026.11.tar.zst | 610 МиБ | 970 | `8adcbe2d9782f91e…` |
<!-- packs:end -->

## packs.json

```json
{
  "version": "2027.01",
  "packs": [
    {"game": "kdr", "version": "2026.11", "file": "kdrport-hd-kdr-2026.11.tar.zst",
     "url": "https://github.com/petrpopov/kdrport-hd/releases/download/hd-2026.11/kdrport-hd-kdr-2026.11.tar.zst",
     "sha256": "…", "size": 1056817158, "files": 1649}
  ]
}
```

- `packs[].version` — версия пака, тег релиза виден в `url` (у разбитого архива — в `parts[].url`).
- Верхнее `version` — самая свежая из версий паков. Его читают Options до появления версий у паков (у них одна версия на все игры); новые Options берут его только для пака без своего поля.
- Архив больше 2 ГиБ режется на части: вместо `url` у пака список `parts` (`file`, `url`, `sha256`, `size`), `sha256` пака — сумма склейки.

Файл правит `tools/manifest.py`, руками его не трогают. Options читают `packs.json` из ветки `main`, поэтому коммит в `main` и есть публикация.

## Выпуск

Архивы собираются из папок `kdrport_hd` на внешнем диске (пути в `tools/pack.sh`, переопределяются `SRC_<game>`), складываются в `dist/` (не в git).

### Новый пак одной игры

```sh
VER=2027.01
tools/pack.sh $VER vz                                  # dist/kdrport-hd-vz-2027.01.tar.zst
gh release create hd-$VER --title "HD $VER (vz)" --notes "Пак vz $VER" \
  dist/kdrport-hd-vz-$VER.tar.zst*                     # части, если архив разрезан
tools/manifest.py --update vz --tag hd-$VER            # остальные записи не меняются
git add packs.json README.md && git commit -m "packs.json: vz $VER" && git push origin main
```

Если релиз с этим тегом уже есть (вышло несколько паков подряд), вместо `gh release create` — `gh release upload hd-$VER dist/kdrport-hd-vz-$VER.tar.zst*`. Файлы можно передать `manifest.py` явно: `tools/manifest.py --update vz --tag hd-$VER dist/kdrport-hd-vz-$VER.tar.zst`.

### Все игры

```sh
VER=2027.01
tools/pack.sh $VER                                     # kdr, pc18, vz
gh release create hd-$VER --title "HD $VER" --notes "Паки kdr, pc18, vz $VER" \
  dist/kdrport-hd-*-$VER.tar.zst* dist/SHA256SUMS
tools/manifest.py $VER                                 # или --version $VER --tag hd-$VER
git add packs.json README.md && git commit -m "packs.json: все паки $VER" && git push origin main
```

Порядок важен: сначала файлы в релизе, потом `packs.json` в `main`, иначе Options увидят ссылку, по которой ещё ничего нет. Старый релиз не удаляется, пока на него ссылается хоть один пак.

## Лицензия и права

Файлы паков это производные (апскейл, перекодирование) от графики и видео игр «Код Доступа: Рай», «Код Доступа: Рай. Ремастер» и «Власть Закона: Полицейские Истории». Права на оригинальные ассеты принадлежат их правообладателям; репозиторий не даёт на них никаких прав и не содержит самих игр. Паки предназначены только для использования вместе с легально полученной копией игры. Скрипты в `tools/` распространяются свободно.
