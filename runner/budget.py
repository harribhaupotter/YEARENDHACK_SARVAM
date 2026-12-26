"""Credit guard. Every attempt is reserved in the ledger before it is sent."""
import config
from db import store


class BudgetExceeded(Exception):
    pass


class Budget:
    def __init__(self, con, run_id, mode, max_credits, model=config.MODEL):
        self.con, self.run_id, self.mode, self.max_credits = con, run_id, mode, max_credits
        self.tts_rate = config.OTHER_TTS_RATES.get(model, config.rate("TTS_CREDITS_PER_10K_CHARS"))
        self.asr_rate = config.rate("ASR_CREDITS_PER_HOUR")
        if mode == "mock":
            self.tts_rate = self.tts_rate if self.tts_rate is not None else config.MOCK_TTS_RATE
            self.asr_rate = self.asr_rate if self.asr_rate is not None else config.MOCK_ASR_RATE
        elif self.tts_rate is None or self.asr_rate is None:
            raise SystemExit("Set TTS_CREDITS_PER_10K_CHARS and ASR_CREDITS_PER_HOUR in .env before a live run.")

    def tts_cost(self, chars):
        return chars * self.tts_rate / 10_000

    def asr_cost(self, seconds):
        return seconds * self.asr_rate / 3600

    def spent(self):
        q = "SELECT COALESCE(SUM(credits),0) FROM credit_ledger WHERE "
        run = self.con.execute(q + "run_id=?", [self.run_id]).fetchone()[0]
        life = self.con.execute(q + "mode='live'").fetchone()[0]
        return run, life

    def check(self, credits):
        run, life = self.spent()
        if run + credits > self.max_credits:
            raise BudgetExceeded(f"needs {credits:.2f}, {self.max_credits - run:.2f} left under --max-credits")
        if self.mode == "live" and life + credits > config.TOTAL_BUDGET:
            raise BudgetExceeded(f"needs {credits:.2f}, {config.TOTAL_BUDGET - life:.2f} left in TOTAL_CREDIT_BUDGET")

    def reserve(self, kind, units, credits=None):
        """credits: the price of anything that is not our own speech or transcription."""
        if credits is None:
            credits = self.tts_cost(units) if kind == "tts" else self.asr_cost(units)
        self.check(credits)
        return store.insert(self.con, "credit_ledger",
                            dict(run_id=self.run_id, mode=self.mode, kind=kind, units=units, credits=credits))

    def settle(self, row, units, credits):
        """The answer says what it really cost. Before that, the most it could cost was booked."""
        store.update(self.con, "credit_ledger", row, dict(units=units, credits=credits))
