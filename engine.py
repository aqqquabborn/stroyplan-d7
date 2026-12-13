"""CPM and non-preemptive parallel schedule generation; time in working days.

Only the Python standard library is needed. The resource schedule is a heuristic,
not an optimal RCPSP solver. Input data are synthetic teaching assumptions.
"""
from copy import deepcopy
import heapq
import math
import random

EPS = 1e-8

def number(x, label, minimum=0, strict=False):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f'{label}: требуется конечное число')
    if x < minimum or (strict and x == minimum):
        raise ValueError(f'{label}: значение должно быть {">" if strict else ">="} {minimum}')
    return x

def validate(model):
    tasks = model.get('tasks', [])
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 100:
        raise ValueError('Нужно от 1 до 100 работ')
    resources = model.get('resources', {})
    if not isinstance(resources, dict):
        raise ValueError('Ресурсы должны быть словарём')
    for key, r in resources.items():
        cap = r.get('capacity')
        number(cap, f'Мощность {key}', 1)
        if int(cap) != cap or cap > 100:
            raise ValueError('Количество бригад должно быть целым от 1 до 100')
        number(r.get('rate', 0), f'Ставка {key}')
        number(r.get('standby_per_extra', 0), f'Доплата {key}')
    ids = [t.get('id') for t in tasks]
    if any(not isinstance(i, str) or not i.strip() for i in ids) or len(set(ids)) != len(ids):
        raise ValueError('Идентификаторы работ должны быть непустыми и уникальными')
    known = set(ids)
    for t in tasks:
        d = number(t.get('duration'), f'Длительность {t["id"]}', strict=True)
        if d > 10000:
            raise ValueError('Длительность не должна превышать 10000 дней')
        lo = number(t.get('optimistic', d), 'Оптимистичная длительность', strict=True)
        hi = number(t.get('pessimistic', d), 'Пессимистичная длительность', strict=True)
        if hi > 10000:
            raise ValueError('Границы длительности не должны превышать 10000 дней')
        if not lo <= d <= hi:
            raise ValueError('Требуется: оптимистичная ≤ обычная ≤ пессимистичная длительность')
        number(t.get('release', 0), 'День доступности')
        preds = t.get('predecessors', [])
        if not isinstance(preds, list) or any(p not in known for p in preds):
            raise ValueError(f'Неизвестная предшествующая работа у {t["id"]}')
        if len(set(preds)) != len(preds):
            raise ValueError('Предшественники не должны повторяться')
        r = t.get('resource')
        units = t.get('units', 1)
        number(units, 'Потребность в бригадах', 1)
        if int(units) != units:
            raise ValueError('Число бригад должно быть целым')
        if r is not None and (r not in resources or units > resources[r]['capacity']):
            raise ValueError(f'Для {t["id"]} не хватает ресурса {r}')
    number(model.get('deadline', 30), 'Срок сдачи', strict=True)
    number(model.get('overhead_per_day', 0), 'Накладные расходы')
    # Kahn's algorithm also provides a reproducible order for stochastic sampling.
    todo = {t['id']: set(t.get('predecessors', [])) for t in tasks}
    order = []
    while todo:
        ready = sorted(k for k, deps in todo.items() if not deps)
        if not ready:
            raise ValueError('Обнаружен цикл зависимостей')
        for k in ready:
            order.append(k)
            del todo[k]
        for deps in todo.values():
            deps.difference_update(ready)
    return order

def cpm(model):
    order = validate(model)
    tasks = {t['id']: t for t in model['tasks']}
    data = {}
    successors = {i: [] for i in order}
    for i in order:
        t = tasks[i]
        for p in t.get('predecessors', []):
            successors[p].append(i)
        start = max([t.get('release', 0)] + [data[p]['ef'] for p in t.get('predecessors', [])])
        data[i] = dict(es=start, ef=start+t['duration'])
    end = max(v['ef'] for v in data.values())
    for i in reversed(order):
        latest = min([data[s]['ls'] for s in successors[i]], default=end)
        data[i].update(lf=latest, ls=latest-tasks[i]['duration'])
        data[i]['slack'] = max(0, data[i]['ls']-data[i]['es'])
    return dict(duration=end, tasks=data,
                critical=[i for i in order if data[i]['slack'] < EPS], order=order)

def schedule(model, policy='slack', priority_model=None):
    if policy not in ('slack', 'shortest', 'id'):
        raise ValueError('Неизвестное правило приоритета')
    network = cpm(model)
    priority_network = cpm(priority_model) if priority_model is not None else network
    priority_tasks = {t['id']: t for t in (priority_model or model)['tasks']}
    tasks = {t['id']: t for t in model['tasks']}
    available = {r: v['capacity'] for r, v in model.get('resources', {}).items()}
    waiting, done, running, data = set(tasks), set(), [], {}
    now = 0.0
    def priority(i):
        if policy == 'slack':
            return (priority_network['tasks'][i]['slack'], -priority_tasks[i]['duration'], i)
        if policy == 'shortest':
            return (priority_tasks[i]['duration'], i)
        return (i,)
    while waiting or running:
        while running and running[0][0] <= now:
            _, i = heapq.heappop(running)
            t = tasks[i]
            if t.get('resource') is not None:
                available[t['resource']] += t.get('units', 1)
            done.add(i)
        ready = sorted((i for i in waiting if set(tasks[i].get('predecessors', [])) <= done
                        and tasks[i].get('release', 0) <= now), key=priority)
        for i in ready:
            t = tasks[i]
            r, units = t.get('resource'), t.get('units', 1)
            if r is not None and available[r] < units:
                continue
            ready_at = max([t.get('release', 0)] + [data[p]['finish'] for p in t.get('predecessors', [])])
            wait = max(0, now-ready_at)
            blockers = [p for p in t.get('predecessors', []) if abs(data[p]['finish']-ready_at) < EPS]
            reason = ('Ожидание свободной бригады: '+model['resources'][r]['name']) if wait > EPS else (
                'После '+', '.join(blockers) if blockers else ('Доступность с дня '+str(ready_at) if ready_at else 'Можно начинать'))
            data[i] = dict(start=now, finish=now+t['duration'], ready=ready_at,
                           resource_wait=wait, reason=reason, resource=r, units=units)
            if r is not None:
                available[r] -= units
            heapq.heappush(running, (data[i]['finish'], i))
            waiting.remove(i)
        if not waiting and not running:
            break
        next_times = [running[0][0]] if running else []
        next_times += [tasks[i].get('release', 0) for i in waiting
                       if set(tasks[i].get('predecessors', [])) <= done and tasks[i].get('release', 0) > now]
        if not next_times:
            raise ValueError('Расписание остановилось: проверьте ресурсы')
        now = min(next_times)
    duration = max(v['finish'] for v in data.values())
    used = {r: sum(tasks[i]['duration']*tasks[i].get('units', 1) for i in tasks if tasks[i].get('resource') == r)
            for r in available}
    labor = sum(used[r]*model['resources'][r].get('rate', 0) for r in used)
    overhead = duration*model.get('overhead_per_day', 0)
    extra = duration*sum(max(0, v['capacity']-1)*v.get('standby_per_extra', 0) for v in model.get('resources', {}).values())
    return dict(duration=duration, cpm=network, tasks=data, labor_cost=labor,
                overhead_cost=overhead, extra_cost=extra, cost=labor+overhead+extra,
                utilization={r: used[r]/(duration*model['resources'][r]['capacity']) for r in used},
                deadline=model.get('deadline', 30), late=max(0, duration-model.get('deadline', 30)), policy=policy)

def quantile(values, q):
    a = sorted(values)
    pos = (len(a)-1)*q
    lo = int(pos)
    hi = min(lo+1, len(a)-1)
    return a[lo]+(a[hi]-a[lo])*(pos-lo)

def risk(model, runs=500, seed=430912, policy='slack'):
    order = validate(model)
    if isinstance(runs, bool) or not isinstance(runs, int) or not 1 <= runs <= 5000:
        raise ValueError('Количество прогонов: целое от 1 до 5000')
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError('Seed должен быть целым')
    rng = random.Random(seed)
    sample = deepcopy(model)
    by_id = {t['id']: t for t in sample['tasks']}
    orig = {t['id']: t for t in model['tasks']}
    durations, critical_counts, costs = [], {i: 0 for i in order}, []
    for _ in range(runs):
        for i in order:
            t = orig[i]
            by_id[i]['duration'] = rng.triangular(t.get('optimistic', t['duration']), t.get('pessimistic', t['duration']), t['duration'])
        result = schedule(sample, policy, priority_model=model)
        durations.append(result['duration'])
        costs.append(result['cost'])
        for i in result['cpm']['critical']:
            critical_counts[i] += 1
    successes = sum(d <= model.get('deadline', 30)+EPS for d in durations)
    probability = successes/runs
    z = 1.96
    center = (probability+z*z/(2*runs))/(1+z*z/runs)
    radius = z*math.sqrt(probability*(1-probability)/runs+z*z/(4*runs*runs))/(1+z*z/runs)
    return dict(runs=runs, seed=seed, mean=sum(durations)/runs, p50=quantile(durations,.5),
                p90=quantile(durations,.9), on_time=probability, on_time_ci95=[max(0,center-radius),min(1,center+radius)],
                mean_cost=sum(costs)/runs, durations=durations,
                critical_frequency={i: critical_counts[i]/runs for i in order})

def scenario(model, delivery_delay=0, finisher_capacity=None, electrician_capacity=None, deadline=None):
    number(delivery_delay, 'Задержка поставки')
    if delivery_delay > 60:
        raise ValueError('Задержка поставки: от 0 до 60 дней')
    result = deepcopy(model)
    if delivery_delay and not any(t['id'] == 'B' for t in result['tasks']):
        raise ValueError('Для задержки поставки нужна работа с кодом B')
    for t in result['tasks']:
        if t['id'] == 'B':
            duration = t['duration']
            for key in ('duration', 'optimistic', 'pessimistic'):
                t[key] = t.get(key, duration) + delivery_delay
    for resource, capacity in [('finish', finisher_capacity), ('electric', electrician_capacity)]:
        if capacity is not None:
            if resource not in result['resources']:
                raise ValueError(f'В модели нет ресурса {resource}')
            result['resources'][resource]['capacity'] = capacity
    if deadline is not None:
        result['deadline'] = deadline
    validate(result)
    return result
