export function isSimpleGreeting(text: string) {
  return /^(?:(?:นีว่า|niva)\s*)?(?:สวัสดี|หวัดดี|hello|hi|hey)(?:\s*(?:ครับ|ค่ะ|คะ|จ้า|จ้ะ|นีว่า|niva))*[\s.!?]*$/iu.test(text.trim());
}

export function greetingReply(text: string, previous = "") {
  if (!isSimpleGreeting(text)) return null;
  const reply = "สวัสดีค่ะ นีว่าอยู่นี่ค่ะ";
  return previous === reply ? "ค่ะ นีว่าฟังอยู่ คุยได้เลยค่ะ" : reply;
}

export function hideGreetingTrace(text: string, trace?: {status: string; steps: Array<{id: string}>}) {
  return isSimpleGreeting(text) && trace?.status === "success" &&
    !trace.steps.some(step => /^(?:action|result)-/.test(step.id));
}
