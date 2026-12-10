from datetime import date, timedelta


async def test_guest_demo_fills_an_empty_workspace_once(client, guest_headers):
    empty = await client.get('/api/state', headers=guest_headers)
    assert empty.status_code == 200
    assert empty.json()['tasks'] == []

    seeded = await client.post('/api/guest/demo', headers=guest_headers)
    assert seeded.status_code == 200, seeded.text
    payload = seeded.json()
    names = [task['name'] for task in payload['tasks']]
    assert len(names) == 6
    assert len(set(names)) == 6
    # Today is intentionally still in progress, so no milestone is unlocked by seeding.
    assert payload['stats']['streak'] == 0
    assert payload['unlocked_reward'] is None
    assert len(payload['rewards']) == 8
    reward_images = {reward['name']: reward['image_url'] for reward in payload['rewards']}
    assert reward_images['周末看一场电影'] == '/uploads/demo/reward-movie.jpg'
    assert reward_images['入手一本新书'] == '/uploads/demo/reward-book.jpg'
    milestone_images = {reward['streak_target']: reward['image_url'] for reward in payload['rewards'] if reward['streak_target']}
    assert milestone_images[3] == '/uploads/demo/milestone-3.jpg'
    assert milestone_images[100] == '/uploads/demo/milestone-100.jpg'
    assert [reward['name'] for reward in payload['rewards']][:4] == [
        '周末看一场电影', '入手一本新书', '3 天连续打卡', '7 天连续打卡']

    by_name = {task['name']: task for task in payload['tasks']}
    assert by_name['背 20 个单词']['progress'] == 6
    assert by_name['背 20 个单词']['target'] == 21
    assert by_name['背 20 个单词']['today_amount'] == 8
    assert by_name['读《原子习惯》25 页']['progress'] == 60
    assert by_name['读《原子习惯》25 页']['daily_plan'] == [25, 25, 25, 0, 25, 25, 25]
    assert by_name['每天喝 8 杯水']['progress'] == 5
    assert by_name['本周跑步 3 次']['weekly_completed'] == (1 if date.fromisoformat(payload['today']).weekday() > 0 else 0)
    assert by_name['TypeScript 进阶']['progress'] == 3
    assert by_name['整理书桌']['is_done'] is True

    daily = [task for task in payload['tasks'] if task['daily_quota'] > 0 or task['daily_plan'] is not None]
    assert len(daily) <= 3

    repeated = await client.post('/api/guest/demo', headers=guest_headers)
    assert repeated.status_code == 200
    assert [task['id'] for task in repeated.json()['tasks']] == [task['id'] for task in payload['tasks']]
    assert len(repeated.json()['rewards']) == len(payload['rewards'])

    history = await client.get('/api/history', headers=guest_headers)
    assert history.status_code == 200
    today = date.fromisoformat(payload['today'])
    days = {entry['date'] for entry in history.json()['history']}
    assert today.isoformat() in days
    assert (today - timedelta(days=6)).isoformat() in days


async def test_guest_demo_never_touches_signed_in_workspaces(client, guest_headers):
    registered = await client.post('/api/auth/register', headers=guest_headers,
                                   json={'username': 'demo-owner', 'password': 'a-long-enough-password'})
    assert registered.status_code in (200, 201), registered.text
    token = registered.json()['access_token']
    response = await client.post('/api/guest/demo', headers={'Authorization': f'Bearer {token}'})
    assert response.status_code == 403
    state = await client.get('/api/state', headers={'Authorization': f'Bearer {token}'})
    assert state.json()['tasks'] == []
