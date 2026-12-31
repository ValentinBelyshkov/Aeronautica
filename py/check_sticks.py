# check_sticks.py standard|jolt. Flies by sticks through the API: the same path as a joystick, only the source of the numbers differs
import sys,time
sys.stdout.reconfigure(encoding='utf-8')
import aeronautica as a
p,s=a.launch('--fly','copter','--physics',sys.argv[1] if len(sys.argv)>1 else 'standard')
bad=0
def st(**k): r=s('pilot',**k); assert r['ok'],r; return r
def ok(n,c,v): 
    global bad; bad+=not c; print('PASS' if c else 'FAIL',n,v,flush=True)
def fly(sticks,sec):
    v0=s.vehicle(); st(sticks=[float(x) for x in sticks]); time.sleep(sec); v=s.vehicle(); st(sticks=[0.,0.,0.,0.]); time.sleep(3.5)
    return v0,v
try:
    print(st(sticks=[0.,0.,-1.,0.],on=True))
    v=s.wait(lambda q:q['vehicles'][0]['mode']=='LOITER',20); ok('LOITER на земле',bool(v),'')
    # arm by the sticks: throttle down, yaw right
    st(sticks=[0.,0.,-1.,1.]); v=s.wait(lambda q:q['vehicles'][0]['armed'],80,1); ok('взвод стиками',bool(v),s.vehicle()['last_text'])
    st(sticks=[0.,0.,-1.,0.]); time.sleep(.5); st(sticks=[0.,0.,.7,0.]); v=s.wait(lambda q:q['vehicles'][0]['rel_alt']>8,20); ok('взлёт газом',bool(v),s.vehicle()['rel_alt'])
    st(sticks=[0.,0.,0.,0.]); time.sleep(4)
    v0=s.vehicle(); time.sleep(5); v=s.vehicle(); ok('висит на месте',abs(v['rel_alt']-v0['rel_alt'])<.5 and abs(v['east']-v0['east'])<.5 and v['speed']<.5,(v['east'],v['north'],v['rel_alt']))
    v0,v=fly([0,.5,0,0],4); ok('тангаж вперёд = на север',v['north']-v0['north']>3 and abs(v['east']-v0['east'])<1.5,v['north']-v0['north'])
    v0,v=fly([.5,0,0,0],4); ok('крен вправо = на восток',v['east']-v0['east']>3 and abs(v['north']-v0['north'])<1.5,v['east']-v0['east'])
    v0,v=fly([0,0,0,.4],2); ok('рыскание вправо',10<(v['rpy_deg'][2]-v0['rpy_deg'][2])%360<200,v['rpy_deg'][2]-v0['rpy_deg'][2])
    v0,v=fly([0,0,.5,0],3); ok('газ вверх',v['rel_alt']-v0['rel_alt']>1,v['rel_alt']-v0['rel_alt'])
    s('camera',mode=0); s('screenshot',name='pilot')
    st(on=False); time.sleep(6); v0=s.vehicle(); time.sleep(3); v=s.vehicle(); ok('управление отдано: висит',v['mode']=='LOITER' and abs(v['rel_alt']-v0['rel_alt'])<.5 and v['speed']<.5,(v['mode'],v['rel_alt'],v['speed']))
    s('mode',id=0,mode='LAND'); ok('посадка',bool(s.wait(lambda q:not q['vehicles'][0]['armed'],60)),s.vehicle()['rel_alt'])
    # button take-off, then manual mode with the throttle down: it must fall like a real one
    st(sticks=[0.,0.,0.,0.],on=True); r=s('takeoff',id=0,alt=12); ok('взлёт кнопкой, потом LOITER',r['ok'] and s.wait(lambda q:q['vehicles'][0]['mode']=='LOITER',5) is not None,(r,s.vehicle()['rel_alt']))
    st(sticks=[0.,0.,-1.,0.]); s('mode',id=0,mode='STABILIZE'); time.sleep(4); v=s.vehicle(); ok('ручной режим, газ в ноль: упал',v['rel_alt']<1,(v['rel_alt'],v['rpy_deg'],v['last_text']))
    time.sleep(3); v=s.vehicle(); print('после падения',v['rel_alt'],v['rpy_deg'],v['armed'],v['last_text']); s('screenshot',name='crash')
    if 'jolt' in sys.argv:
        st(sticks=[0.,0.,0.,0.]); r=s('takeoff',id=0,alt=2); time.sleep(4); st(on=False); s('goto',id=0,east=-44,north=-40,alt=2); time.sleep(12); v=s.vehicle()
        s('screenshot',name='wall2'); ok('после удара лежит на земле, не под ней',v['speed']<.2 and -.12<v['rel_alt']<3,(r,v['east'],v['north'],v['rel_alt'],v['rpy_deg'],v['last_text']))
finally:
    s('quit')
    try: p.wait(8)
    except Exception: p.kill()
print('ошибок',bad)
