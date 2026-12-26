"""GCC validator tests. Valid-vector check digits are COMPUTED here (not
hardcoded guesses) so the algorithm under test is exercised against
independently-derived fixtures."""

import pytest

from gateway.gcc_validators import (
    validate_ae_emirates_id,
    validate_bh_cpr,
    validate_kw_civil_id,
    validate_om_civil_number,
    validate_qa_qid,
    validate_sa_national_id,
)



def luhn_check_digit(payload: str) -> str:
    """Compute the Luhn check digit for `payload` (digits without the check)."""
    total = 0
    # check digit position is parity 1 (not doubled); iterate payload right-to-left
    for i, ch in enumerate(reversed(payload)):
        d = int(ch)
        if i % 2 == 0:  # these become "every second from right" once check appended
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def saudi_check_digit(nine_digits: str) -> str:
    total = 0
    for i, ch in enumerate(nine_digits):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n = (n // 10) + (n % 10)
        total += n
    return str((10 - total % 10) % 10)


def kw_check_digit(eleven_digits: str) -> str:
    weights = (2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
    total = sum(int(c) * w for c, w in zip(eleven_digits, weights))
    return str(11 - (total % 11))


# ---- UAE Emirates ID ----

class TestUAEEmiratesID:
    def test_valid_computed_vector(self):
        payload = "78419901234567"
        valid = payload + luhn_check_digit(payload)
        assert validate_ae_emirates_id(valid)

    def test_valid_with_dashes(self):
        payload = "78419881234567"
        valid = payload + luhn_check_digit(payload)
        dashed = f"{valid[:3]}-{valid[3:7]}-{valid[7:14]}-{valid[14]}"
        assert validate_ae_emirates_id(dashed)

    def test_bad_luhn_rejected(self):
        payload = "78419901234567"
        valid = payload + luhn_check_digit(payload)
        bad_check = str((int(valid[-1]) + 1) % 10)
        assert not validate_ae_emirates_id(payload + bad_check)

    def test_wrong_prefix_rejected(self):
        assert not validate_ae_emirates_id("123199012345678")

    def test_wrong_length_rejected(self):
        assert not validate_ae_emirates_id("78419901234567")
        assert not validate_ae_emirates_id("7841990123456789")

    def test_arabic_indic_digits_accepted(self):
        payload = "78419951234567"
        valid = payload + luhn_check_digit(payload)
        arabic = valid.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        assert validate_ae_emirates_id(arabic)


# ---- Saudi NID / Iqama ----

class TestSaudiNationalID:
    def test_valid_citizen_vector(self):
        nine = "101234567"
        valid = nine + saudi_check_digit(nine)
        assert validate_sa_national_id(valid)
        assert valid[0] == "1"

    def test_valid_iqama_vector(self):
        nine = "210000000"
        valid = nine + saudi_check_digit(nine)
        assert validate_sa_national_id(valid)
        assert valid[0] == "2"

    def test_bad_check_rejected(self):
        nine = "101234567"
        valid = nine + saudi_check_digit(nine)
        bad = valid[:-1] + str((int(valid[-1]) + 3) % 10)
        assert not validate_sa_national_id(bad)

    def test_leading_digit_must_be_1_or_2(self):
        nine = "301234567"
        assert not validate_sa_national_id(nine + saudi_check_digit(nine))

    def test_length_enforced(self):
        assert not validate_sa_national_id("10123456789")
        assert not validate_sa_national_id("10123456")


# ---- Qatar QID ----

class TestQatarQID:
    @pytest.mark.parametrize("qid", ["29512345678", "30456789012", "28800000000"])
    def test_format_only_accepts_century_2_or_3(self, qid):
        assert validate_qa_qid(qid)

    def test_leading_other_rejected(self):
        assert not validate_qa_qid("19512345678")
        assert not validate_qa_qid("49512345678")

    def test_length_enforced(self):
        assert not validate_qa_qid("2951234567")
        assert not validate_qa_qid("295123456789")

    def test_arabic_indic_accepted(self):
        qid = "29512345678".translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        assert validate_qa_qid(qid)


# ---- Kuwait Civil ID ----

class TestKuwaitCivilID:
    def test_valid_computed_vector(self):
        eleven = "29503040123"  # century 2, yymmdd plausible, serial
        valid = eleven + kw_check_digit(eleven)
        assert validate_kw_civil_id(valid)

    def test_bad_check_rejected(self):
        eleven = "29503040123"
        valid = eleven + kw_check_digit(eleven)
        bad = valid[:-1] + str((int(valid[-1]) + 1) % 10)
        assert not validate_kw_civil_id(bad)

    def test_invalid_month_rejected(self):
        eleven = "21313040123"  # month 13
        assert not validate_kw_civil_id(eleven + kw_check_digit(eleven))

    def test_invalid_day_rejected(self):
        eleven = "29503320123"  # day 32
        assert not validate_kw_civil_id(eleven + kw_check_digit(eleven))

    def test_first_digit_must_be_1_2_or_3(self):
        eleven = "49503040123"
        assert not validate_kw_civil_id(eleven + kw_check_digit(eleven))


# ---- Bahrain CPR ----

class TestBahrainCPR:
    @pytest.mark.parametrize("cpr", ["950303123", "880112456", "200501789"])
    def test_format_only_valid(self, cpr):
        assert validate_bh_cpr(cpr)

    def test_bad_month_rejected(self):
        assert not validate_bh_cpr("951330123")

    def test_wrong_length_rejected(self):
        assert not validate_bh_cpr("95030312")
        assert not validate_bh_cpr("9503031234")


# ---- Oman ----

class TestOmanCivilNumber:
    @pytest.mark.parametrize("num", ["12345678", "123456789"])
    def test_8_or_9_digits(self, num):
        assert validate_om_civil_number(num)

    def test_other_lengths_rejected(self):
        assert not validate_om_civil_number("1234567")
        assert not validate_om_civil_number("1234567890")
