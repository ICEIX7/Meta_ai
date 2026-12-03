from app.prompt.interruption import interruption_guidance


def request():
    return {"context_task_id":"chat", "conversation_interruption":{"chatId":"chat","at":1000,"delivery":"interrupted_not_fully_heard","previousUser":"อธิบายสามข้อ","reply":"หนึ่ง สอง สาม","heardPrefix":"หนึ่ง","interruption":"ขอข้อสอง"}}


def test_recent_interrupt_reconciles_topic_and_correction_without_claiming_undo():
    text=interruption_guidance(request(),"ขอข้อสอง",1100)
    assert "อธิบายสามข้อ" in text and "ขอข้อสอง" in text
    assert "NOT necessarily heard" in text and "NOT cancelled or undone" in text
    assert "approval" in text


def test_other_chat_stale_and_other_command_do_not_reuse_interruption():
    for key,value in [("chatId","other"),("at",-180000),("interruption","อย่างอื่น")]:
        data=request();data["conversation_interruption"][key]=value
        assert interruption_guidance(data,"ขอข้อสอง",1100)==""
