"""Read ticket availability from the provider websites."""
import re
from dataclasses import dataclass
from datetime import date

RAILWAY = "https://eticket.uzrailpass.uz/uz/home"
BUS_URL = re.compile(r"https://avtoticket\.uz/trips/\d+/\d+/(\d{4}-\d{2}-\d{2})/?")
MONTHS = "yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr".split()


@dataclass(frozen=True)
class Offer:
    key: str
    label: str
    departure: str
    seats: int
    price: str


def bus_offers(rows):
    return [
        Offer(f"{name}|{departure}|{model}", f"{name} ({model})",
              departure.splitlines()[0], max(0, int(seats)), price)
        for name, departure, model, seats, price in rows
    ]


def rail_offers(rows):
    offers = []
    for departure, name, number, unavailable, fares in rows:
        if unavailable:
            continue
        if not number or not fares or len(fares) % 3:
            raise ValueError("Poyezd vagonlari yoki joylar soni o‘qilmadi")
        for kind, seats, price in zip(fares[::3], fares[1::3], fares[2::3]):
            offers.append(Offer(f"{departure}|{number}|{kind}", f"{name} {number} · {kind}",
                                departure, max(0, int(seats)), price))
    return offers


def check_page(response):
    if response is None or not response.ok:
        status = response.status if response else "noma’lum"
        raise ValueError(f"Sahifa yuklanmadi (HTTP {status})")


def check_bus(page, watch, day):
    check_page(page.goto(watch["url"], wait_until="domcontentloaded"))
    if not BUS_URL.fullmatch(page.url):
        raise ValueError("Avtoticket boshqa sahifaga yo‘naltirdi")
    page.get_by_role("button", name=day.isoformat(), exact=True).wait_for()
    rows = page.locator("button.at-trip")
    empty = page.get_by_role("heading", name=re.compile("Нет рейсов на эту дату|Bu sanada reys", re.I))
    rows.first.or_(empty).first.wait_for()
    data = rows.evaluate_all("""rows => rows.map(row =>
        ['name', 'time--departure', 'model', 'seats', 'price'].map(
            key => row.querySelector('.at-trip__' + key)?.innerText.trim() ?? ''
        )
    )""")
    if any(not all(row) or row[1].splitlines()[-1] != day.isoformat() for row in data):
        raise ValueError("Avtoticket reysining sanasi yoki joylar soni tasdiqlanmadi")
    return bus_offers(data), watch["url"]


def select_station(page, field, station):
    dialog = page.get_by_role("dialog", name=field, exact=True).last
    if not dialog.is_visible():
        page.get_by_role("button", name=re.compile(f"^{field}", re.I)).click()
    dialog.get_by_role("textbox").fill(station)
    option = dialog.get_by_role("option", name=re.compile(f"^{re.escape(station)}$", re.I))
    option.click()
    dialog.wait_for(state="hidden")


def select_rail_date(page, day):
    dialog = page.get_by_role("dialog", name="Sanani tanlang").last
    if not dialog.is_visible():
        page.get_by_role("button", name=re.compile("^Borish", re.I)).click()
    month = MONTHS[day.month - 1]
    wanted_month = f"{month} {day.year}".casefold()
    for _ in range(13):
        displayed_months = [name.strip().casefold()
                            for name in dialog.locator(".ngb-dp-month-name").all_inner_texts()]
        if wanted_month in displayed_months:
            break
        next_month = dialog.get_by_role("button", name="Next month", exact=True)
        if next_month.is_disabled():
            raise ValueError("Safar sanasi taqvimda mavjud emas")
        next_month.click()
    else:
        raise ValueError("Safar oyi taqvimda topilmadi")
    day_name = re.compile(rf"\b{day.day}-{month}, {day.year}$", re.I)
    dialog.get_by_role("gridcell", name=day_name).click()


def check_rail(page, watch, day):
    check_page(page.goto(RAILWAY, wait_until="domcontentloaded"))
    select_station(page, "Qayerdan", watch["from"])
    select_station(page, "Qayerga", watch["to"])
    select_rail_date(page, day)
    page.get_by_role("region", name="Train search form").get_by_role("button", name=re.compile("^Izlash$", re.I)).click()
    page.wait_for_url("**/uz/pages/trains-page")
    month = MONTHS[day.month - 1]
    page.get_by_role("heading", name=re.compile(f"^0?{day.day} {month}, {day.year}$", re.I)).wait_for()
    rows = page.locator("li.direction__item")
    empty = page.get_by_text(re.compile(r"^Poyezdlar (topilmadi|mavjud emas)$", re.I))
    rows.first.or_(empty).first.wait_for()
    return rail_offers(read_rail_rows(rows)), RAILWAY


def read_rail_rows(rows):
    return rows.evaluate_all("""rows => rows.map(row => {
        const text = selector => row.querySelector(selector)?.innerText.trim() ?? '';
        const [name, number] = text(':scope > .info__item').split('\\n');
        return [
            text('.info__part--first').split('\\n')[0],
            name,
            number ?? '',
            Boolean(row.querySelector('.train-sold')) ||
                row.innerText.includes('Faqat kassada sotiladi'),
            [...row.querySelectorAll('.info__part--third > .info__item')]
                .map(cell => cell.innerText.trim())
        ];
    })""")


