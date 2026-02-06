import asyncio
import random
import os
from playwright.async_api import async_playwright

# --- 配置区 ---
KEYWORDS = ["互赞", "回赞", "点赞必回", "互粉互赞", "求赞", "互点", "互赞互收藏", "回赞必回"]
TARGET_PER_KEYWORD = 150
TOTAL_MAX_LIMIT = 2000 
RAW_COOKIE = "abRequestId=dc697-6768c67cd2f0; acw_tc=0a00ddd717698780283248354ebe3568bc5631562866bdd9dc25b5c2dae046"
# --------------

def parse_cookie_string(cookie_str):
    cookies = []
    for item in cookie_str.split(';'):
        if '=' in item:
            name, value = item.strip().split('=', 1)
            cookies.append({"name": name.strip(), "value": value.strip(), "domain": ".xiaohongshu.com", "path": "/"})
    return cookies

async def run_task():
    total_success = 0  # 放在外面防止报错
    async with async_playwright() as p:
        print(f"⚙️ 启动 [极限网络容错模式]...")
        browser = await p.chromium.launch(
            headless=False, 
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-http2"] # 某些集群环境关闭 http2 更稳定
        )
        
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            ignore_https_errors=True # 忽略证书错误
        )
        
        await context.add_cookies(parse_cookie_string(RAW_COOKIE))
        page = await context.new_page()

        try:
            for keyword in KEYWORDS:
                if total_success >= TOTAL_MAX_LIMIT: break

                print(f"\n🔎 --- 搜索关键词: 【{keyword}】 ---")
                
                success_load = False
                for retry in range(2):
                    try:
                        # 极限超时 120 秒，只要页面开始下载(commit)就继续
                        await page.goto(
                            f"https://www.xiaohongshu.com/search_result?keyword={keyword}", 
                            wait_until="commit", 
                            timeout=120000 
                        )
                        print("⏳ 强制等待渲染 20 秒...")
                        await asyncio.sleep(20) 
                        
                        if await page.locator("section.note-item").count() > 0:
                            success_load = True
                            break
                        else:
                            # 存一张图看看到底卡在哪里了
                            await page.screenshot(path="debug_load.png")
                            print("⚠️ 页面框架已出，但没看到内容，继续尝试...")
                    except Exception as e:
                        print(f"⚠️ 第 {retry+1} 次尝试失败: 网络连接超时")
                        await asyncio.sleep(10)
                
                if not success_load:
                    print(f"❌ 关键词【{keyword}】彻底无法加载，跳过。")
                    continue

                # --- 点赞逻辑 ---
                kw_success = 0
                fail_streak = 0 
                while kw_success < TARGET_PER_KEYWORD:
                    notes = page.locator("section.note-item")
                    count = await notes.count()
                    found = False
                    for i in range(count):
                        if kw_success >= TARGET_PER_KEYWORD: break
                        note = notes.nth(i)
                        try:
                            # 直接找点赞按钮，不看标题了，减少 DOM 操作
                            like_wrapper = note.locator(".like-wrapper")
                            if await like_wrapper.count() > 0:
                                if await like_wrapper.locator("svg.is-active").count() == 0:
                                    await note.scroll_into_view_if_needed()
                                    await like_wrapper.evaluate("node => node.click()")
                                    total_success += 1
                                    kw_success += 1
                                    found = True
                                    print(f"❤️  [{total_success}] 点赞成功")
                                    await asyncio.sleep(random.uniform(30, 60))
                        except: continue

                    if not found: fail_streak += 1
                    await page.mouse.wheel(0, 3000)
                    await asyncio.sleep(8)
                    if fail_streak > 10: break

        except Exception as e:
            print(f"💥 运行崩溃: {e}")
        finally:
            print(f"🎉 任务结束。总计点赞: {total_success}")
            await browser.close()

if __name__ == "__main__":
    asyncio.run(run_task())