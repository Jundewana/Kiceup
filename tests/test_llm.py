

def test_kunci_gemini_cadangan_berurutan_tanpa_duplikat(monkeypatch):
    from dalang import llm
    monkeypatch.setattr(llm, "load_dotenv", lambda *a, **k: None)
    for n in ["GEMINI_API_KEY"] + [f"GEMINI_API_KEY_{i}" for i in range(2, 10)]:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "a")
    monkeypatch.setenv("GEMINI_API_KEY_2", "b")
    monkeypatch.setenv("GEMINI_API_KEY_3", "a")
    assert llm.kunci_gemini() == ["a", "b"]
    assert llm.KUOTA_HABIS.search("RateLimitError: 429 RESOURCE_EXHAUSTED") and not llm.KUOTA_HABIS.search("JSON rusak")


def test_kunci_groq_dan_rotasi_saat_kuota_habis(monkeypatch, tmp_path):
    from dalang import llm
    monkeypatch.setattr(llm, "load_dotenv", lambda *a, **k: None)
    for n in ["GROQ_API_KEY"] + [f"GROQ_API_KEY_{i}" for i in range(2, 10)]:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "g1")
    monkeypatch.setenv("GROQ_API_KEY_2", "g2")
    assert llm.kunci_groq() == ["g1", "g2"] and llm.kunci_untuk("groq/x") == ["g1", "g2"] and llm.kunci_untuk("lain/x") == []

    dipakai = []

    class Resp:
        class choices: pass
    def palsu(model, messages, timeout, temperature, **ekstra):
        dipakai.append(ekstra.get("api_key"))
        if len(dipakai) == 1:
            raise RuntimeError("RateLimitError 429 tokens per day (TPD)")
        r = Resp(); m = type("M", (), {"content": "ok"})(); r.choices = [type("C", (), {"message": m})()]; return r

    c = llm.LLMClient("x", models=["groq/m"], root=tmp_path, use_cache=False)
    c._call = lambda model, messages: (palsu(model, messages, 1, 0, **({"api_key": llm.kunci_untuk(model)[c._kunci_ke.get("groq", 0) % 2]})), {}, 0.0) and ("ok", {}, 0.0)
    assert c.complete([{"role": "user", "content": "hai"}]) == "ok"
    assert dipakai == ["g1", "g2"]                      # kunci pertama kena kuota, kunci kedua dipakai


def test_model_claude_lewat_cli_tanpa_alat_lalu_cadangan_bila_gagal(tmp_path, monkeypatch):
    import json
    import subprocess

    from dalang import llm
    perintah = []

    def jalankan(cmd, **kw):
        perintah.append((cmd, kw))
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"result": "halo", "usage": {"input_tokens": 7, "output_tokens": 2}}), "")

    monkeypatch.setattr(llm.shutil, "which", lambda nama: "claude")
    monkeypatch.setattr(llm.subprocess, "run", jalankan)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "jangan-dipakai")
    c = llm.LLMClient("kreatif", models=["claude-cli/claude-sonnet-5-6"], root=tmp_path, use_cache=False)
    assert c.complete([{"role": "user", "content": "hai"}]) == "halo"
    cmd, kw = perintah[0]
    assert cmd[cmd.index("--model") + 1] == "claude-sonnet-5-6" and cmd[cmd.index("--tools") + 1] == ""
    assert "ANTHROPIC_API_KEY" not in kw["env"] and kw["input"] == "hai"

    monkeypatch.setattr(llm.shutil, "which", lambda nama: None)

    class Jawab:
        choices = [type("P", (), {"message": type("M", (), {"content": "cadangan"})})]
        usage = None

    c = llm.LLMClient("kreatif", models=["claude-cli/x", "gemini/y"], root=tmp_path, use_cache=False, retries=0)
    monkeypatch.setattr(c, "_call", lambda m, p, asli=c._call: asli(m, p) if m.startswith("claude") else ("cadangan", {}, 0.0))
    assert c.complete([{"role": "user", "content": "hai"}]) == "cadangan" and c.last_model == "gemini/y"
