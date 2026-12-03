"""Conservative text-field review; no invented acoustic word timestamps."""
import re
from app.voice.assessment import comparable_transcript
from app.voice.code_switch import extracted_numbers

NUMBER = r'ศูนย์|หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า|สิบ|ยี่|ร้อย|พัน|หมื่น|แสน|ล้าน|ครึ่ง'


def critical_fields(text):
    value = comparable_transcript(text)
    targets = re.findall(r'(?:เพลง|ศิลปิน|ชื่อ|คุณ|นาย|นางสาว|แอป|โปรแกรม|เว็บไซต์|ไฟล์)\s*(.+)', value)
    targets += re.findall(r'(?:เปิด|ปิด|ลบ|ส่ง|โอน|บันทึก|ติดตั้ง|แก้)\s*(.+)', value)
    targets = [re.sub(r'(?:(?:ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คะ)\s*)+[.!?\s]*$', '', item).strip() for item in targets]
    targets = [item for item in targets if item]
    return {'negation': re.findall(r'ไม่(?:ต้อง|ใช่|ให้|เอา)?|อย่า|ห้าม|\b(?:not|never|don\W?t)\b', value),
        'numbers': extracted_numbers(value),
        'operations': re.findall(r'เปิด|ปิด|หยุด|ลบ|ส่ง|โอน|ตั้ง|เพิ่ม|ลด|บันทึก|ติดตั้ง|แก้|\b(?:open|close|delete|send|stop)\b', value),
        'named_targets': targets}


def critical_disagreement(left, right):
    a, b = critical_fields(left), critical_fields(right)
    return [key for key in a if a[key] != b[key]]


def dictionary_suggestions(text, memories):
    result = []
    for memory in list(memories)[-30:][::-1]:
        meta = getattr(memory, 'metadata', {}) or {}
        if meta.get('memory_type') != 'asr_correction' or meta.get('verified') is not True or meta.get('source') != 'owner_confirmed_dictionary':
            continue
        heard, correct = str(meta.get('heard', '')).strip(), str(meta.get('correct', '')).strip()
        if not 1 <= len(heard) <= 80 or not 1 <= len(correct) <= 80 or heard.casefold() == correct.casefold():
            continue
        pattern = (r'(?<![A-Za-z0-9])' + re.escape(heard) + r'(?![A-Za-z0-9])') if re.fullmatch(r'[A-Za-z0-9 ]+', heard) else re.escape(heard)
        if re.search(pattern, text, re.I) and {'heard': heard, 'correct': correct} not in result:
            result.append({'heard': heard, 'correct': correct})
        if len(result) == 3:
            break
    return result
