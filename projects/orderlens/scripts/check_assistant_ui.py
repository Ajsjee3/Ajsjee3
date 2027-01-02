"""GitHub Actions의 Chrome·ChromeDriver와 별도 Selenium 설치로 데모를 확인합니다."""

import shutil
import socket
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import uvicorn
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait

from orderlens.config import Settings
from orderlens.main import create_app
from orderlens.migrations import upgrade_database
from scripts.assistant_demo import demo_app
from scripts.check_deployment import insert_before_approval, mixed_sample


def verify_import(driver, wait, element, file):
    element('a[href="/order-import"]').click()
    wait.until(lambda _: element("#file")).send_keys(str(file))
    element("#key").send_keys("local-test-reader-key")
    element("#preview").click()
    wait.until(lambda _: "적재 권한" in element("#note").text)
    assert not element("#save").is_enabled()
    element("#key").clear()
    element("#key").send_keys("local-test-import-key")
    with TemporaryDirectory() as tmp:
        invalid = Path(tmp) / "invalid.csv"
        invalid.write_bytes(file.read_bytes().replace(b"12000", b"10000", 1).replace(b"15000", b"-1"))
        element("#file").clear()
        element("#file").send_keys(str(invalid))
        element("#preview").click()
        wait.until(lambda _: "충돌 1 · 오류 1" in element("#counts").text)
        assert not element("#save").is_enabled()
    element("#file").clear()
    element("#file").send_keys(str(file))
    element("#preview").click()
    wait.until(lambda _: "신규 2 · 중복 1" in element("#counts").text)
    assert len(driver.find_elements(By.CSS_SELECTOR, "tbody tr")) == 3
    driver.set_window_size(390, 844)
    assert driver.execute_script("return document.documentElement.scrollWidth <= window.innerWidth")
    element("#save").click()
    wait.until(lambda _: "저장 2건" in element("#note").text)
    assert not element("#key").get_attribute("value")
    element("#key").send_keys("local-test-import-key")
    element("#preview").click()
    wait.until(lambda _: "모두 중복" in element("#note").text)
    assert not element("#save").is_enabled()
    element('a[href="/assistant"]').click()
    wait.until(lambda _: element("#key")).send_keys("local-test-reader-key")
    element('[data-intent="drafts"]').click()
    wait.until(lambda _: len(driver.find_elements(By.CSS_SELECTOR, "textarea")) == 2)
    print("CSV browser OK: roles, errors blocked, mobile, approval, replay blocked, drafts")

    element('a[href="/order-import"]').click()
    writer = "local-test-import-key"
    with TemporaryDirectory() as tmp:
        mixed = Path(tmp) / "mixed.csv"
        mixed.write_bytes(mixed_sample())
        wait.until(lambda _: element("#file")).send_keys(str(mixed))
        element("#key").send_keys(writer)
        element("#preview").click()
        wait.until(lambda _: "신규 3 · 중복 1" in element("#counts").text)
        insert_before_approval(urlsplit(driver.current_url).port, writer, mixed.read_bytes())
        element("#save").click()
        wait.until(lambda _: "저장 1건 · 중복 1건 · 거부 1건" in element("#note").text)
        assert "미리보기에서 중복 1건 제외" in element("#counts").text
        rows = driver.find_elements(By.CSS_SELECTOR, "tbody tr")
        assert [row.find_element(By.TAG_NAME, "td").text for row in rows] == ["1", "3", "4"]
        assert [row.get_attribute("data-status") for row in rows] == [
            "accepted", "revision_conflict", "duplicate"
        ]
        assert "버전 충돌" in rows[1].text and "먼저 저장된 값" in rows[1].text
        assert not element("#key").get_attribute("value") and not element("#save").is_enabled()
        assert driver.execute_script("return document.documentElement.scrollWidth <= window.innerWidth")
        element("#key").send_keys(writer)
        assert not element("#review").is_displayed()
        element("#preview").click()
        wait.until(lambda _: "충돌 1 · 오류 0" in element("#counts").text)
        assert not element("#save").is_enabled()
    print("CSV browser OK: original rows 1/3/4, partial save, key cleared, recheck blocked")


def verify(url, *, importing=False):
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1280,900")
    service = Service(executable_path=shutil.which("chromedriver"))
    with webdriver.Chrome(service=service, options=options) as driver:
        wait = WebDriverWait(driver, 12)

        def element(selector):
            return driver.find_element(By.CSS_SELECTOR, selector)

        def visible_counts():
            return [s.text for s in driver.find_elements(By.CSS_SELECTOR, ".stat strong")]

        driver.get(url)
        if importing:
            return verify_import(driver, wait, element, Path("data/orders_sample.csv").resolve())
        wait.until(lambda _: visible_counts() == ["120건", "40건", "20건", "20건"])
        assert len(driver.find_elements(By.CSS_SELECTOR, "article")) == 5
        element("#more").click()
        assert len(driver.find_elements(By.CSS_SELECTOR, "article")) == 10
        Select(element("#source")).select_by_value("market_a")
        wait.until(lambda _: visible_counts() == ["42건", "14건", "7건", "7건"])
        element('[data-intent="drafts"]').click()
        edit = wait.until(lambda _: element("textarea"))
        assert "출고" in edit.get_attribute("value")
        edit.send_keys(" 검토")
        assert edit.get_attribute("value").endswith("검토")
        driver.set_window_size(390, 844)
        assert driver.execute_script(
            "return document.documentElement.scrollWidth <= window.innerWidth"
        )
        field = element("#query")
        for query in ("최근 한 달 배송 지연", "오늘 우리집 주문 보여줘"):
            field.clear()
            field.send_keys(query)
            element("#submit").click()
            wait.until(lambda _: "기간별·개인별" in element("#message").text)
            assert not visible_counts() and not driver.find_elements(By.CSS_SELECTOR, "textarea")
            assert not driver.find_elements(By.CSS_SELECTOR, "article")
            element('[data-intent="delays"]').click()
            wait.until(lambda _: element("article"))
        field.clear()
        field.send_keys("지연 안내문을 고객에게 보내 주세요")
        element("#submit").click()
        wait.until(lambda _: "할 수 없습니다" in element("#message").text)
        assert not driver.find_elements(By.CSS_SELECTOR, "article")
        print("Chrome OK: overview, more, channel, draft edit, mobile width, period cleared, sending declined")


def serve(*, importing=False):
    with TemporaryDirectory(prefix="orderlens-browser-") as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        if importing:
            settings = Settings(database_url=f"sqlite:///{tmp}/import.db",
                                api_key="local-test-import-key",
                                read_only_api_key="local-test-reader-key")
            upgrade_database(settings.database_url)
            app = create_app(settings)
        else:
            app = demo_app(Path(tmp))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("데모를 시작할 수 없습니다.")
                time.sleep(0.05)
            verify(f"http://127.0.0.1:{sock.getsockname()[1]}/assistant", importing=importing)
        finally:
            server.should_exit = True
            thread.join(timeout=10)


if __name__ == "__main__":
    serve()
    serve(importing=True)
