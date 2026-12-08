# frozen_string_literal: true
# 우아약: 제약사별 · 알약 모양·색상별 목록 페이지
require_relative 'hub_common'

module WooaLists
  SOURCE = '식품의약품안전처 의약품개요정보(e약은요)·낱알식별 정보 기준입니다. 이 목록은 약을 고르거나 확정하는 용도가 아닙니다. 모양과 색이 같은 약이 많으므로 정체를 모르는 약은 먹지 말고 약사에게 확인하세요.'
  SHAPE = { '원형' => 'round', '타원형' => 'oval', '장방형' => 'oblong', '삼각형' => 'triangle', '사각형' => 'square',
            '오각형' => 'pentagon', '육각형' => 'hexagon', '팔각형' => 'octagon', '마름모형' => 'diamond', '반원형' => 'half-round', '기타' => 'etc' }.freeze

  class Generator < Jekyll::Generator
    safe true
    priority :low

    def generate(site)
      path = File.join(site.source, '_rawdata/drugs.json')
      return unless File.exist?(path)

      @site = site
      @made = 0
      drugs = JSON.parse(File.read(path, encoding: 'utf-8')).reject { |d| d['slug'].to_s.empty? }
      company = company_pages(drugs)
      shape = pill_pages(drugs)
      by_slug = drugs.to_h { |d| [d['slug'], d] }
      site.pages.each do |page|
        next unless page.data['layout'] == 'drug'

        d = by_slug[page.data['slug']]
        next unless d

        links = []
        url = company[d['entpName'].to_s.strip]
        links << { 'name' => "#{d['entpName']}의 다른 약", 'url' => url } if url
        s = shape[[d['drugShape'].to_s, color(d)]]
        links << { 'name' => "#{color(d)} #{d['drugShape']} 알약 모아보기", 'url' => s } if s
        page.data['listLinks'] = links
      end
      Jekyll.logger.info 'ListGenerator:', "제약사·알약 모양 페이지 #{@made}개"
    end

    private

    def color(drug)
      drug['colorClass1'].to_s.split(',').first.to_s.strip
    end

    def add(dir, title, desc, body)
      body << %(<p class="hub-note">#{WooaHub.h(SOURCE)}</p>)
      @site.pages << WooaHub::Page.new(@site, dir, title, desc[0, 155], body)
      @made += 1
    end

    def crumb(*parts)
      s = +%(<nav class="breadcrumb"><a href="/">홈</a>)
      parts.each do |text, url|
        s << '<span>›</span>'
        s << (url ? %(<a href="#{WooaHub.h(url)}">#{WooaHub.h(text)}</a>) : %(<span>#{WooaHub.h(text)}</span>))
      end
      s << '</nav>'
    end

    def head(title, sub, lead)
      %(<div class="hub-header"><h1>#{WooaHub.h(title)}</h1><p>#{WooaHub.h(sub)}</p></div><p class="hub-lead">#{WooaHub.h(lead)}</p>)
    end

    def section(title, inner)
      %(<div class="hub-section"><h2>#{WooaHub.h(title)}</h2>#{inner}</div>)
    end

    def cards(list)
      s = +'<div class="hub-grid">'
      list.sort_by { |d| d['itemName'].to_s }.each_with_index do |d, i|
        s << %(</div>#{WooaHub::AD}<div class="hub-grid">) if i == 30
        mark = [d['printFront'], d['printBack']].map(&:to_s).reject { |v| v.empty? || v == '-' }
        look = [color(d), d['drugShape']].map(&:to_s).reject(&:empty?).join(' ')
        efcy = d['efcyQesitm'].to_s.gsub(/<[^>]+>/, ' ').sub(/\A\s*이 약은\s*/, '').gsub(/\s+/, ' ').strip
        s << %(<a href="/drug/#{WooaHub.h(d['slug'])}/" class="hub-card"><span class="hub-card-name">#{WooaHub.h(Jekyll.display_name(d['itemName']))}</span>)
        s << %(<span class="hub-card-sub">#{WooaHub.h(d['entpName'])}</span>)
        s << %(<span class="hub-card-addr">#{WooaHub.h([look, mark.empty? ? '' : "표시 #{mark.join(' / ')}"].reject(&:empty?).join(' · '))}</span>) unless look.empty? && mark.empty?
        s << %(<span class="hub-card-extra">#{WooaHub.h(efcy.length > 60 ? "#{efcy[0, 60]}…" : efcy)}</span>) unless efcy.empty?
        s << '</a>'
      end
      s << '</div>'
    end

    def company_pages(drugs)
      groups = drugs.group_by { |d| d['entpName'].to_s.strip }.select { |k, l| !k.empty? && l.size >= 3 }
      used = Hash.new(0)
      urls = groups.keys.sort.to_h do |name|
        base = WooaHub.slugify(name)
        used[base] += 1
        [name, "/company/#{used[base] > 1 ? "#{base}-#{used[base]}" : base}/"]
      end
      groups.each do |name, list|
        names = list.map { |d| Jekyll.display_name(d['itemName']) }.sort
        lead = "#{name}의 의약품 중 효능·용법 정보를 확인할 수 있는 품목은 #{list.size}개입니다. #{names.first(5).join(', ')} 등이 있습니다."
        body = +crumb(['제약사별', '/company/'], [name, nil])
        body << head("#{name} 의약품", "#{list.size}개 품목", lead)
        body << WooaHub::AD
        body << cards(list)
        body << WooaHub.faq([["#{name}의 약에는 어떤 것이 있나요?", "#{names.first(10).join(', ')}#{names.size > 10 ? ' 등' : ''}입니다."],
                             ['목록에 없는 약은 판매하지 않는 건가요?', '아닙니다. 식약처 의약품개요정보에 실린 품목만 모은 것이라 전체 허가 품목과 다릅니다.']])
        add(urls[name][1..-2], "#{name} 의약품 #{list.size}개 - 효능·복용법", lead, body)
      end
      body = +crumb(['제약사별', nil])
      body << head('제약사별 의약품', "#{groups.size}개 제약사", '제약사를 고르면 해당 회사의 의약품 효능과 복용법을 볼 수 있습니다.')
      body << WooaHub::AD
      body << WooaHub.chips(groups.map { |n, l| [n, l.size, urls[n]] }.sort_by { |_, c, _| -c })
      add('company', '제약사별 의약품 목록', '제약사별 의약품 효능·복용법 목록.', body)
      urls
    end

    def pill_pages(drugs)
      pills = drugs.select { |d| SHAPE[d['drugShape'].to_s] && !color(d).empty? }
      combos = pills.group_by { |d| [d['drugShape'], color(d)] }.select { |_, l| l.size >= 3 }
      colors = pills.group_by { |d| color(d) }.select { |_, l| l.size >= 3 }
      shapes = pills.group_by { |d| d['drugShape'] }.select { |_, l| l.size >= 3 }
      cslug = colors.keys.sort.each_with_index.to_h { |c, i| [c, WooaHub.slugify(c).empty? ? "color-#{i}" : WooaHub.slugify(c)] }
      urls = combos.keys.to_h { |s, c| [[s, c], "/pill/#{SHAPE[s]}/#{cslug[c] || WooaHub.slugify(c)}/"] }

      page = lambda do |dir, name, list, crumbs, chips_title, chips|
        marks = list.count { |d| !d['printFront'].to_s.empty? }
        lead = "#{name} 중 낱알식별 정보가 있는 약은 #{WooaHub.comma(list.size)}개입니다. 앞면 표시(각인)가 있는 약은 #{WooaHub.comma(marks)}개이므로 글자를 함께 대조하세요."
        body = +crumb(*crumbs)
        body << head(name, "#{WooaHub.comma(list.size)}개", lead)
        body << WooaHub::AD
        body << section(chips_title, WooaHub.chips(chips)) unless chips.empty?
        body << cards(list.sort_by { |d| d['itemName'].to_s }.first(150))
        body << %(<p class="hub-note">전체 #{WooaHub.comma(list.size)}개 중 150개를 보여줍니다.</p>) if list.size > 150
        body << WooaHub.faq([['모양과 색만으로 약을 알 수 있나요?', '알 수 없습니다. 같은 모양·색의 약이 많아 앞뒤 표시, 분할선, 크기를 모두 확인해야 하며 최종 확인은 약사에게 받으세요.'],
                             ['남은 약은 어떻게 버리나요?', '약국이나 보건소의 폐의약품 수거함에 버리세요. 변기나 싱크대에 버리면 안 됩니다.']])
        add(dir, "#{name} #{list.size}개 - 알약 모양으로 찾기", lead, body)
      end

      combos.each do |(s, c), list|
        others = combos.keys.select { |s2, c2| s2 == s && c2 != c }.map { |k| [k[1], combos[k].size, urls[k]] }.sort_by { |_, n, _| -n }
        page.call(urls[[s, c]][1..-2], "#{c} #{s} 알약", list, [['알약 모양', '/pill/'], [s, "/pill/#{SHAPE[s]}/"], [c, nil]], "#{s}의 다른 색", others)
      end
      shapes.each do |s, list|
        chips = combos.keys.select { |s2, _| s2 == s }.map { |k| [k[1], combos[k].size, urls[k]] }.sort_by { |_, n, _| -n }
        page.call("pill/#{SHAPE[s]}", "#{s} 알약", list, [['알약 모양', '/pill/'], [s, nil]], '색상별', chips)
      end
      colors.each do |c, list|
        chips = combos.keys.select { |_, c2| c2 == c }.map { |k| [k[0], combos[k].size, urls[k]] }.sort_by { |_, n, _| -n }
        page.call("pill/color/#{cslug[c]}", "#{c} 알약", list, [['알약 모양', '/pill/'], [c, nil]], '모양별', chips)
      end

      body = +crumb(['알약 모양', nil])
      body << head('알약 모양·색상으로 찾기', "#{WooaHub.comma(pills.size)}개 품목", '알약의 모양과 색을 고르면 후보 약의 표시(각인)와 효능을 볼 수 있습니다.')
      body << WooaHub::AD
      body << section('모양별', WooaHub.chips(shapes.map { |s, l| [s, l.size, "/pill/#{SHAPE[s]}/"] }.sort_by { |_, n, _| -n }))
      body << section('색상별', WooaHub.chips(colors.map { |c, l| [c, l.size, "/pill/color/#{cslug[c]}/"] }.sort_by { |_, n, _| -n }))
      add('pill', '알약 모양·색상으로 찾기', '알약 모양과 색상별 의약품 목록과 각인 표시.', body)
      urls
    end
  end
end
