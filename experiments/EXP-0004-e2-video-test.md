# EXP-0004 — E2 video: DVI 640×480@60 тестовый узор

Дата: 2026-12-01. Предшественники: EXP-0003 (пины/HDMI-сеть из схемы), EXP-0001 (D-0008).

## Дизайн (выведен из требований, не копирован)

- Растр 640×480@60: 800×525, пиксельный 25.2 МГц.
- Клокинг: 27 МГц → rPLL (IDIV 3, FBDIV 14 → CLKOUT 126 МГц; ODIV 4 → VCO 504)
  → CLKDIV /5 → 25.2 МГц. DDR ×5 = 10 бит/пиксель (OSER10).
- TMDS 8b/10b: собственный энкодер из правил минимизации переходов и
  DC-баланса; независимая Python-модель `tools/tmds_ref.py` строит символ
  иначе (MSB-first список + прямой подсчёт диспаратности).
- Псевдо-TMDS вывод: ELVDS_OBUF на верифицированных пинах банка 0 (3.3 В):
  CK 69/68, D0 71/70 (blue+syncs), D1 73/72 (green), D2 75/74 (red).
- Узор: 8 цветных полос по 80 px + белый маркер 8×8, движущийся по кадрам
  (проверка живой развёртки, не статичной картинки).

## Проверки

- model+simulation (`nix develop --command bash tools/sim_video_e2.sh`):
  - **PASS: 4096 TMDS vectors match independent reference** (256 байт
    исчерпывающе + случайные + все 4 control-кода), `artifacts/video_e2/sim_tmds.log`.
  - **PASS: raster 800x525, active 640x480, hs 96, frames=2**,
    `artifacts/video_e2/sim_raster.log`.
  - Оба теста прошли с первой попытки.
- synthesis+timing (`tools/build_video_test.sh`):
  LUT4 **140/8640**, DFF 88/6480, ALU 256, IOB 9, IOLOGICO 4 (OSER10),
  rPLL 1/2, CLKDIV 1/8, BSRAM 0.
  fmax pclk **131.61 МГц (PASS at 27)**; требуется 25.2 МГц — запас >5×.
  Ограничение отчёта: домен FCLK 126 МГц обслуживается жёстким OSER10,
  nextpnr репортит только pclk; стабильность TMDS на 126 МГц — предмет
  физического наблюдения, не timing-отчёта.
- hardware load: `openFPGALoader -b tangnano9k artifacts/video_e2/video_test.fs`
  → **CRC Success** (`artifacts/video_e2/flash_20261201.log`).
  Битстрим SHA256 `afe30d2baee1b8e570e26d1940fc4835db25ee48117ccbee979221b0fbd22528`.
- [ ] Физическое наблюдение монитора оператором (ожидание: 8 полос,
      белый маркер бежит внизу, изображение стабильно).

## Неудачные попытки (сохранены)

1. Собственный blackbox CLKDIV с портом RESET конфликтовал с библиотечным
   (порт RESETN) — yosys ERROR; blackbox удалён, использован библиотечный.
2. rPLL FBDIV_SEL=55 (ожидание VCO=FCLKIN/IDIV*FBDIV): apycula считает
   VCO=CLKOUT*ODIV → 2016 МГц вне 400–1200. Исправлено: FBDIV_SEL=13,
   ODIV_SEL=4 → VCO 504. Итераций сборки до успеха: 3.

## Следующее

После подтверждения монитора: E2-геймплей — вертикальный срез физики игрока
(симуляция против оракула), затем тайловый рендер поверх этого видеотракта.
