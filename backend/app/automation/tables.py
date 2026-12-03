import csv
from datetime import date, datetime, time
from io import BytesIO, StringIO
from pathlib import PurePath
import re
from zipfile import ZipFile, BadZipFile
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook

MAX_BYTES = 2_000_000
MAX_ROWS = 500
MAX_COLUMNS = 40


def _value(cell):
    value = cell.value
    if cell.data_type == 'f':
        raise ValueError('ไฟล์มีสูตร Excel กรุณาแปลงเป็นค่าคงที่ก่อน ไม่รันหรือเดาผลสูตรค่ะ')
    if cell.data_type == 'e':
        raise ValueError('ไฟล์มีเซลล์ผิดพลาด กรุณาตรวจข้อมูลก่อนค่ะ')
    if value is None:
        return ''
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, bool):
        return 'TRUE' if value else 'FALSE'
    if isinstance(value, int) and re.fullmatch(r'0{2,40}', cell.number_format):
        return str(value).zfill(len(cell.number_format))
    return str(value)


def _excel_row(row):
    values = [_value(cell) for cell in row]
    while values and not values[-1].strip():
        values.pop()
    return values


def read_table(filename: str, data: bytes, sheet: str = '') -> dict:
    if not data or len(data) > MAX_BYTES:
        raise ValueError('ไฟล์ต้องไม่ว่างและไม่เกิน 2 MB ค่ะ')
    suffix = PurePath(filename).suffix.lower()
    sheets = []
    if suffix == '.csv':
        try:
            text = data.decode('utf-8-sig')
        except UnicodeError as exc:
            raise ValueError('กรุณาบันทึก CSV เป็น UTF-8 ก่อนค่ะ') from exc
        try:
            dialect = csv.Sniffer().sniff(text[:8000], delimiters=',;\t')
        except csv.Error:
            dialect = csv.excel
        source = csv.reader(StringIO(text), dialect, strict=True)
        selected = ''
        workbook = None
    elif suffix == '.xlsx':
        try:
            with ZipFile(BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > 2000 or sum(item.file_size for item in entries) > 20_000_000:
                    raise ValueError('Excel มีข้อมูลขยายใหญ่เกินขอบเขตค่ะ')
                for item in entries:
                    if item.filename.lower().endswith('.xml'):
                        xml = archive.read(item)
                        if b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():
                            raise ValueError('ไม่รองรับโครงสร้าง XML ภายนอกใน Excel ค่ะ')
            workbook = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
            sheets = workbook.sheetnames
            selected = sheet or sheets[0]
            if selected not in sheets:
                workbook.close()
                raise ValueError('ไม่พบชีตที่เลือกค่ะ')
            worksheet = workbook[selected]
            if (worksheet.max_column or 0) > MAX_COLUMNS or (worksheet.max_row or 0) > 2001:
                workbook.close()
                raise ValueError('พื้นที่ชีตเกินขอบเขต กรุณาตัดคอลัมน์หรือแถวที่ไม่ใช้ก่อนค่ะ')
            source = (_excel_row(row) for row in worksheet.iter_rows(max_col=MAX_COLUMNS + 1))
        except (BadZipFile, KeyError, OSError, ParseError) as exc:
            raise ValueError('อ่านไฟล์ Excel ไม่ได้ค่ะ') from exc
    else:
        raise ValueError('รองรับเฉพาะ .xlsx และ .csv ค่ะ ไม่รันแมโคร')
    try:
        rows = []
        for physical, row in enumerate(source):
            if physical > 2000:
                raise ValueError('ไฟล์มีแถวหรือพื้นที่ว่างเกินขอบเขต กรุณาตัดส่วนที่ไม่ใช้ก่อนค่ะ')
            if len(row) > MAX_COLUMNS:
                raise ValueError('รองรับไม่เกิน 40 คอลัมน์ค่ะ')
            if any(len(value) > 2000 for value in row):
                raise ValueError('ข้อมูลในเซลล์ยาวเกิน 2,000 ตัวอักษรค่ะ')
            if any(value.strip() for value in row):
                rows.append(row)
            if len(rows) > MAX_ROWS + 1:
                raise ValueError('รองรับไม่เกิน 500 รายการต่อครั้งค่ะ')
    except (csv.Error, ParseError) as exc:
        raise ValueError('โครงสร้าง CSV ไม่ถูกต้องค่ะ') from exc
    finally:
        if workbook is not None:
            workbook.close()
    if len(rows) < 2:
        raise ValueError('ต้องมีหัวคอลัมน์และข้อมูลอย่างน้อยหนึ่งรายการค่ะ')
    if suffix == '.xlsx':
        while rows[0] and not rows[0][-1].strip():
            rows[0].pop()
        width = len(rows[0])
        if any(any(value.strip() for value in row[width:]) for row in rows[1:]):
            raise ValueError('มีข้อมูลในคอลัมน์ที่ไม่มีหัวข้อค่ะ')
        rows = [row[:width] for row in rows]
    headers = [value.strip() for value in rows[0]]
    if any(not value or len(value) > 120 for value in headers) or len(set(headers)) != len(headers):
        raise ValueError('หัวคอลัมน์ต้องไม่ว่าง ไม่ซ้ำ และยาวไม่เกิน 120 ตัวอักษรค่ะ')
    records = []
    for number, row in enumerate(rows[1:], 2):
        if len(row) > len(headers):
            raise ValueError(f'แถว {number} มีข้อมูลเกินจำนวนหัวคอลัมน์ค่ะ')
        records.append(dict(zip(headers, row + [''] * (len(headers) - len(row)))))
    return {'headers': headers, 'rows': records, 'sheets': sheets, 'sheet': selected}
