export function verificationLabel(verification: { passed?: boolean; status?: string }): { title: string; detail: string } {
  if (verification.status === "needs_clarification") {
    return { title: "รอคำยืนยัน", detail: "ยังไม่ได้ลงมือทำ · ต้องระบุเป้าหมายก่อน" };
  }
  return verification.passed
    ? { title: "ตรวจเงื่อนไขระบบแล้ว", detail: "ผ่านเงื่อนไขที่ตรวจได้ · ไม่ใช่การรับรองความถูกต้องของคำตอบทั้งหมด" }
    : { title: "ต้องตรวจสอบเพิ่มเติม", detail: "เงื่อนไขบางข้อยังไม่ผ่าน · ยังไม่ยืนยันผลงาน" };
}
