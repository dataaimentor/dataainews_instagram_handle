from datetime import date
PALETTES = [
 {"name":"electric-lime","navy":"#14213D","purple":"#6A00F4","accent":"#B8F35A","pinks":"#FF6B9A","blue":"#64D2FF","yellow":"#FFE66D","panel":"#F6F8EF"},
 {"name":"coral-ocean","navy":"#152238","purple":"#4355DB","accent":"#FF7058","pinks":"#FFC6B8","blue":"#8DE0DD","yellow":"#F8D477","panel":"#F5F4F0"},
 {"name":"violet-citrus","navy":"#1B1640","purple":"#7B2FF7","accent":"#D4FF52","pinks":"#F9A8D4","blue":"#A8D8FF","yellow":"#FFE08A","panel":"#F7F3FF"},
 {"name":"mint-graphite","navy":"#152B2B","purple":"#0F766E","accent":"#F4A261","pinks":"#F4B6C2","blue":"#90E0D0","yellow":"#F6E27F","panel":"#F1F8F5"},
 {"name":"sunset-indigo","navy":"#201A3A","purple":"#4F46E5","accent":"#FF8A5B","pinks":"#FFB4A2","blue":"#9BC4F5","yellow":"#F9E076","panel":"#F8F3F0"},
 {"name":"berry-ice","navy":"#251437","purple":"#9D174D","accent":"#6EE7D8","pinks":"#F9A8D4","blue":"#A5D8FF","yellow":"#FFE08A","panel":"#FCF4FA"},
]
LAYOUTS = ['split','timeline','cards','quote','diagram','dashboard','editorial','stacked']
def design_for_date(date_str):
 day=date.fromisoformat(date_str).toordinal()
 return {'palette':PALETTES[day%len(PALETTES)],'layout_cycle':LAYOUTS[day%len(LAYOUTS):]+LAYOUTS[:day%len(LAYOUTS)]}
