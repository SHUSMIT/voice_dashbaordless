"""Local phone profile directory. Public demo aliases never identify phone accounts."""
import sqlite3
import secrets
from contextlib import closing
import phonenumbers
from fastapi import HTTPException
from config import S

def db():
    c = sqlite3.connect(S.db_path, timeout=10)
    c.row_factory = sqlite3.Row
    return c


def profiles():
    with closing(db()) as c:
        c.execute("""create table if not exists phone_profiles(
          id text primary key, phone text not null unique, name text not null, role text not null,
          address text not null, service text not null, receive integer default 0)""")
        return {r['id']:dict(r) for r in c.execute("select * from phone_profiles")}


directory = profiles()


def normalize(value):
    try:
        n = phonenumbers.parse(value, 'IN')
        if (not n.extension and phonenumbers.region_code_for_number(n) in ('US','IN') and phonenumbers.is_valid_number(n)
                and phonenumbers.number_type(n) in (0,1,2,6)):
            phone = phonenumbers.format_number(n,phonenumbers.PhoneNumberFormat.E164)
            if phone not in (S.twilio_number, S.inbound_number):
                return phone
    except phonenumbers.NumberParseException:
        pass
    raise HTTPException(422,"Enter a valid US (+1) or Indian (+91) number.")


def lookup(phone):
    return next((p for p in directory.values() if p['phone']==phone),None)


def register(phone, name, role, address, service, receive=False):
    phone=normalize(phone)
    if lookup(phone):
        raise HTTPException(409,"This number is already registered.")
    if role not in ('customer','provider') or not 1<=len(name.strip())<=60 or not 2<=len(address.strip())<=140:
        raise HTTPException(422,"Provide a name, address and role.")
    uid='u_'+secrets.token_hex(10)
    data=dict(id=uid,phone=phone,name=name.strip(),role=role,address=address.strip(),
              service=service if role=='provider' else '',receive=int(receive))
    with closing(db()) as c,c:
        c.execute("insert into phone_profiles values (:id,:phone,:name,:role,:address,:service,:receive)",data)
    directory[uid]=data
    return data


def set_calls(uid, enabled):
    with closing(db()) as c,c:
        c.execute("update phone_profiles set receive=? where id=?", (int(enabled),uid))
    directory[uid]['receive']=int(enabled)
