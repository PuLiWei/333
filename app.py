import os
from flask import Flask, jsonify, request, render_template
import pandas as pd
import zipfile

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# CSV_PATH = os.path.join(BASE_DIR, 'data', '全国高考录取数据_2016-2020.csv')

# 数据清洗
ZIP_PATH = os.path.join(BASE_DIR, '全国高考录取数据_2016-2020.zip')
with zipfile.ZipFile(ZIP_PATH) as z:
    with z.open('全国高考录取数据_2016-2020.csv') as f:
        df = pd.read_csv(f, encoding='utf-8-sig')
df.columns = [c.strip() for c in df.columns]
df['学校'] = df['学校'].astype(str).str.strip()
df['学校省份'] = df['学校省份'].astype(str).str.strip()
df['学校城市'] = df['学校城市'].astype(str).str.strip()

for col in ['最低分', '最低排位', '平均分']:
    df[col] = pd.to_numeric(df[col], errors='coerce')

df = df[df['批次'].str.contains('专科', na=False) & ~df['批次'].str.contains('本科', na=False)]


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/trend')
def trend():
    g = df.groupby('年份').agg(最低分=('最低分', 'mean'), 平均分=('平均分', 'mean')).reset_index()
    return jsonify(g.where(pd.notnull(g), None).to_dict(orient='records'))


@app.route('/api/province_top')
def province_top():
    year = request.args.get('year', '2020')
    d = df[df['年份'] == int(year)].groupby('学校省份')['学校'].nunique().nlargest(10).reset_index()
    d.columns = ['省份', '院校数']
    return jsonify(d.to_dict(orient='records'))


# 【新增】省份-分数段热力图接口
@app.route('/api/province_heatmap')
def province_heatmap():
    year = request.args.get('year', '2020')
    d = df[df['年份'] == int(year)][['学校省份', '最低分']].dropna()

    # 按照 50 分一个区间划分
    bins = list(range(100, 551, 50))
    labels = [f"{bins[i]}-{bins[i + 1]}" for i in range(len(bins) - 1)]
    d['分数段'] = pd.cut(d['最低分'], bins=bins, labels=labels, right=False)

    # 统计各省份各分数段的院校数量
    counts = d.groupby(['学校省份', '分数段']).size().reset_index(name='count')

    # 获取前 10 个招生院校最多的省份（让热力图更集中好看）
    top_provinces = d['学校省份'].value_counts().nlargest(10).index.tolist()
    counts = counts[counts['学校省份'].isin(top_provinces)]

    # 按 ECharts 热力图格式 [省份索引, 分数段索引, 数量] 构建
    result = []
    for _, row in counts.iterrows():
        prov_idx = top_provinces.index(row['学校省份'])
        score_idx = labels.index(row['分数段'])
        result.append([prov_idx, score_idx, row['count']])

    return jsonify({
        'xAxis': top_provinces,
        'yAxis': labels,
        'data': result
    })


@app.route('/api/top_schools')
def top_schools():
    year = request.args.get('year', '2020')
    d = df[df['年份'] == int(year)].groupby('学校').agg(最低分=('最低分', 'mean')).nlargest(10, '最低分').reset_index()
    return jsonify(d.to_dict(orient='records'))


@app.route('/api/city_top')
def city_top():
    year = request.args.get('year', '2020')
    d = df[df['年份'] == int(year)].groupby('学校城市')['学校'].nunique().nlargest(5).reset_index()
    d.columns = ['城市', '院校数']
    return jsonify(d.to_dict(orient='records'))


@app.route('/api/scatter')
def scatter():
    year = request.args.get('year', '2020')
    d = df[df['年份'] == int(year)][['最低分', '平均分', '学校']].dropna().sample(n=min(100, len(df)), random_state=42)
    return jsonify(d.to_dict(orient='records'))


@app.route('/api/map_china')
def map_china():
    year = request.args.get('year', '2020')
    d = df[df['年份'] == int(year)].groupby('学校省份')['学校'].nunique().reset_index(name='value')
    mapping = {'广西壮族自治区': '广西', '内蒙古自治区': '内蒙古', '宁夏回族自治区': '宁夏', '新疆维吾尔自治区': '新疆',
               '西藏自治区': '西藏'}
    d['name'] = d['学校省份'].replace(mapping)
    d['name'] = d['name'].str.replace('市', '')
    return jsonify(d.to_dict(orient='records'))


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000)
