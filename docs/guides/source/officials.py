from common import *

SITE = 'food.rajalakshmi.org'

c = cover('Overview for Officials · Food & Beverage Committee', 'REC Food',
          'The college’s own platform for campus canteens and shops: what it offers, who manages what, and how each role uses it.',
          ['Students', 'Back office (food office)', 'Shop admins', 'Counter staff'],
          f'<b>{SITE}</b><br>Rajalakshmi Engineering College, Thandalam, Chennai',
          'Presentation document · Version 1.0 · December 2026')

toc = '''<div class="page toc"><h2>Contents</h2><ol>
<li>REC Food at a glance <span>what the portal offers</span></li>
<li>Who does what <span>roles and hierarchy</span></li>
<li>The student experience <span>order, pay, collect</span></li>
<li>Back office: the food office <span>main administrators</span></li>
<li>Shops, offers & promotions <span>managed centrally</span></li>
<li>Reports, analytics & activity logs <span>oversight</span></li>
<li>College-wide switches <span>pause ordering, restrict years</span></li>
<li>Shop admins <span>running a shop day to day</span></li>
<li>Counter staff (sub-admins) <span>limited access</span></li>
<li>Access at a glance <span>permission table</span></li>
<li>Money, safety & reliability <span>payments, refunds, security</span></li>
<li>Getting started <span>checklist for go-live</span></li>
</ol>
<div class="box info" style="margin-top:10mm"><b class="t">About this document</b>A non-technical overview of REC Food for the food & beverage committee and college officials. Screens are from a demo setup with sample shops, students and prices.</div></div>'''

# 1 ---------------------------------------------------------------
s1 = section(1, 'REC Food at a glance', 'REC Food lets students and staff order from every campus canteen and shop on their phone, pay instantly, and collect their food without standing in a long queue. The food office sees everything in one place.')
s1 += '<div class="grid">' + ''.join([
    card('phone', 'Order from anywhere', 'Works on any phone or laptop browser and can be installed like an app. No app store needed.'),
    card('wallet', 'Cashless payments', 'REC wallet or UPI / cards / net banking through PayU. No cash handling at the counter.'),
    card('clock', 'Shorter queues', 'Students order ahead; counters only hand over. Rush-hour safe: stock never oversells.'),
    card('chef', 'Made-to-order tracking', 'Kitchens update steps (accepted → cooking → ready); students see it live and get an email.'),
    card('tag', 'Offers & coupons', 'Automatic discounts and coupon codes with limits, per shop or campus-wide.'),
    card('image', 'Promotion banners', 'A slideshow on the student home page for deals, club events and college notices.'),
    card('chart', 'Reports & analytics', 'Revenue per shop, transactions, trends and CSV exports for accounts.'),
    card('shield', 'Accountability', 'Every action by shops and students is logged. Refunds are automatic and traceable.'),
    card('mail', 'Professional emails', 'Branded REC Food emails for sign-up, order confirmation, ready and refunds.'),
]) + '</div>'
s1 += '<h3>One order, start to finish</h3><div class="flow"><div><b>Student orders</b>Picks a shop and items on the phone</div><div class="arrow">›</div><div><b>Pays</b>Wallet or UPI; offer applied</div><div class="arrow">›</div><div><b>Shop prepares</b>Order appears instantly at the shop</div><div class="arrow">›</div><div><b>Hand-over</b>Counter verifies the order number</div><div class="arrow">›</div><div><b>Records</b>Bill, reports, logs for the office</div></div></div>'

s1b = '<div class="page"><h3 style="margin-top:0">What students see</h3>' + phones(
    phone('s05-home', 'Home: banners, search, categories', 'sm'), phone('s07-shop', 'A shop with its deals', 'sm'),
    phone('s11-cart-bill', 'Cart with offer savings', 'sm')) + '<h3>What the food office sees</h3>' + desk('a02-overview', 'Back-office overview: users, shops, orders, revenue, daily activity and shop performance') + '</div>'

# 2 ---------------------------------------------------------------
s2 = section(2, 'Who does what', 'REC Food has four kinds of accounts. Each one sees only what it needs.')
s2 += '''<div class="tree">
<div class="lvl"><div class="node a"><b>Main administrators</b>Food office / F&amp;B committee<br>All shops, users, money, settings</div></div>
<div class="line"></div>
<div class="lvl"><div class="node s"><b>Shop admin</b>REC Main Canteen</div><div class="node s"><b>Shop admin</b>Hot Kitchen</div><div class="node s"><b>Shop admin</b>Juice &amp; Snacks Corner</div><div class="node s"><b>Shop admin</b>Campus Stationery</div></div>
<div class="line"></div>
<div class="lvl"><div class="node c"><b>Counter staff</b>(sub-admins)<br>Any number per shop</div><div class="node c"><b>Counter staff</b>(sub-admins)<br>Any number per shop</div></div>
<div class="line"></div>
<div class="lvl"><div class="node u" style="min-width:120mm"><b>Students &amp; staff</b>Order from any open shop · pay · collect</div></div>
</div>'''
s2 += '<table><tr><th style="width:24%">Role</th><th style="width:22%">Created by</th><th>What they look after</th></tr>' + ''.join(
    f'<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td></tr>' for a, b, c in [
        ('Main administrator', 'Set up at installation', 'Whole platform: shops and their admins, users, offers, banners, reports, logs, college-wide switches, wallet adjustments.'),
        ('Shop admin', 'Main administrator, when creating the shop', 'One shop: menu and prices, stock, opening/closing, orders and hand-over, the shop’s offers, its counter staff and its sales.'),
        ('Counter staff (sub-admin)', 'That shop’s admin', 'Day-to-day counter work in that shop only: products and stock, orders, transactions, offers. No dashboard money totals, no staff management.'),
        ('Student / staff', 'Self sign-up with college email', 'Ordering, paying, tracking and their own history and wallet.')]) + '</table>'
s2 += box('tip', 'Each shop is walled off', 'A shop admin or counter staff member can never see another shop’s orders, products, money or students’ details beyond their own orders.') + '</div>'

# 3 ---------------------------------------------------------------
s3 = section(3, 'The student experience', 'Simple, familiar and mobile-first, modelled on popular food apps. A separate illustrated Student Guide explains every screen.')
s3 += phones(phone('s02b-register-filled', 'Sign up: roll no., year, department', 'sm'), phone('s04-otp', 'Email verified with a code', 'sm'), phone('s12-pay-sheet', 'Pay by wallet or UPI', 'sm'), phone('s15-progress', 'Live progress', 'sm'))
s3 += '<div class="grid two">' + card('user', 'Verified college accounts', 'Sign-up needs a college email verified by a 6-digit code. Students pick their year and one of the 36 REC programmes (UG, PG, Ph.D.).') + \
      card('cart', 'Order and pay in under a minute', 'Search shops and items, see open/closed status, add to cart, see offers and the exact bill, then pay.') + \
      card('receipt', 'Order number & bill', 'Each paid order gets a number to show at the counter, a printable bill and a confirmation email.') + \
      card('wallet', 'Refunds without paperwork', 'Uncollected or rejected orders are refunded to the REC wallet automatically, with an email.') + '</div></div>'

# 4 ---------------------------------------------------------------
s4 = section(4, 'Back office: the food office', 'Main administrators sign in at <b>' + SITE + '/backoffice</b>. The left menu groups everything into Manage, Finance and Activity. A shop picker at the top narrows every page to one shop.')
s4 += desk('a02-overview', 'Overview: total users, shops, orders and revenue; daily activity; payment types; performance of each shop') + '</div>'
s4 += '<div class="page"><h3 style="margin-top:0">Users</h3>' + desk('a06-users', 'All accounts with role, roll number and join date; filter by admins, shop admins, students') + \
      dots('Find any student or staff account; see role, roll number and when they joined.', 'Remove accounts that should no longer have access.',
           'Wallet balances are adjusted by the food office from the Admin site (section 7); every change is recorded.') + '</div>'

# 5 ---------------------------------------------------------------
s5 = section(5, 'Shops, offers & promotions')
s5 += '<h3 style="margin-top:0">Shops</h3>' + desk('a03-shops', 'Every shop with its location, open/active status and quick actions')
s5 += '<div class="cols"><div class="text">' + steps(
    '<b>Create a shop</b>: name, description, location, photo, last order time and how long an order stays valid for pickup.',
    'In the same form, create the <b>shop admin’s login</b> (name, email, password) — the shop is ready to use immediately.',
    'Turn on <b>Made-to-order shop</b> for kitchens that cook after ordering, and edit the steps students will see: rename them, pick an icon, add, remove or reorder. Default steps: Order accepted → Started cooking → Food ready for pickup.',
    'Edit, deactivate or reopen a shop at any time; open its page for products, transactions and analytics.') + '</div>' + \
    '<figure class="desk" style="width:74mm;flex:none"><div class="bar"><i></i><i></i><i></i></div><img src="img/a05c-create-shop.png"><figcaption>Made-to-order steps editor</figcaption></figure></div></div>'

s5b = '<div class="page"><h3 style="margin-top:0">Offers & coupons</h3>' + desk('a08-offers', 'Campus-wide and shop offers, with usage counts; pause or edit any time') + \
    '<div class="cols"><div class="text">' + dots(
        '<b>Automatic offers</b> apply by themselves (e.g. “Lunch hour 10% off above ₹150”). <b>Coupons</b> need a code (e.g. WELCOME20).',
        'Percentage or flat amount, with a maximum discount and a minimum order.',
        'Limit by shop, start/end date and time, total uses and uses per student.',
        'The discount is always calculated by the system, never by the phone, and shows on the student’s bill and in reports.') + \
    '</div><figure class="desk" style="width:52mm;flex:none"><div class="bar"><i></i><i></i><i></i></div><img src="img/a09c-offer-form.png"><figcaption>Creating an offer</figcaption></figure></div></div>' + \
    '<div class="page"><h3 style="margin-top:0">Promotion banners</h3>' + desk('a10-banners', 'Banners: live preview of the student home slideshow, and the list with drag-to-reorder') + \
    dots('Promote canteen deals, club and department events, or college notices on the student home page.', 'The slideshow sits right below the top bar on every student’s home screen, above the search bar.') + '</div>'
s5c = '<div class="page">' + desk('a11-banner-edit', 'Editing a banner: desktop and phone pictures, title, where a tap goes, schedule') + dots(
    'Upload a wide picture (2400 × 960, 5 : 2) and optionally a phone picture (1080 × 540, 2 : 1). A built-in <b>Size guide</b> explains this.',
    'Choose where a tap goes: nothing, a shop, a page in REC Food or an outside website (e.g. an event registration form).',
    'Schedule <b>Show from</b> / <b>Hide after</b> dates, switch a banner off, and set the order with arrows or drag and drop.') + \
    box('tip', 'Good banners', 'Keep words in the middle of the picture, use large text, and keep each banner to one message.') + '</div>'

# 6 ---------------------------------------------------------------
s6 = section(6, 'Reports, analytics & activity logs', 'Everything that happens is visible to the food office, per shop or for the whole campus, and can be exported to CSV/Excel.')
s6 += desk('a13-reports', 'Financial reports: revenue, refunds, net revenue, average order value and transactions for each shop, for any date range')
s6 += '<div class="grid two" style="margin-top:0">' + card('receipt', 'Transactions', 'Every payment and refund with shop, student, amount, method and order number. Filter by shop, type, status and date; export.') + \
      card('chart', 'Analytics', 'Revenue and order trends, payment methods, conversion from visit to paid order, and customer insights.') + '</div></div>'
s6b = '<div class="page">' + desk('a07-transactions', 'All transactions, filterable and exportable', cls='half') + desk('a14-shop-logs', 'Shop activity log: who in which shop did what, and when (orders handed over, stock changes, products edited)', cls='half') + \
    box('info', 'Student activity is logged too', 'Views, cart changes, orders and profile actions are recorded per student, which helps with any dispute (“I paid but didn’t get my food”).') + '</div>'

# 7 ---------------------------------------------------------------
s7 = section(7, 'College-wide switches', 'From the <b>REC Food Admin</b> site (' + SITE + '/admin), the food office controls access for the whole campus without any technical help.')
s7 += desk('a17c-settings-top', 'Site configuration: login, registration and ordering switches, then year-wise and department-wise restrictions')
s7 += '<table><tr><th>Switch</th><th>Use it when…</th></tr>' + ''.join(f'<tr><td><b>{a}</b></td><td>{b}</td></tr>' for a, b in [
    ('Ordering enabled', 'Pause all orders campus-wide (e.g. holidays, exam days, an event).'),
    ('Registration enabled', 'Stop new sign-ups (e.g. outside admission time).'),
    ('Login enabled', 'Temporarily close the portal for students.'),
    ('Year-wise restrictions', 'Allow or block login, sign-up or ordering for chosen years (e.g. only 1st years during orientation).'),
    ('Department-wise restrictions', 'The same, for chosen departments.'),
    ('Academic years & departments', 'Maintain the lists shown on the sign-up form (36 REC programmes are already loaded).'),
    ('Users → wallet balance', 'Add to or correct a student’s REC wallet. Recorded as a transaction.')]) + '</table></div>'

# 8 ---------------------------------------------------------------
s8 = section(8, 'Shop admins', 'Each shop has its own admin, who signs in at <b>' + SITE + '/shopadmin</b> and sees only their shop.')
s8 += desk('h01-overview', 'Shop dashboard: products, today’s orders, revenue, monthly sales, top products; open/close the shop and set pickup time in one tap', 'demoapp.tech/shopadmin')
s8 += '<div class="grid">' + card('store', 'Open / close the shop', 'One button; closed shops stop taking orders instantly. Set the last order time and how long orders stay valid.') + \
      card('tag', 'Menu & stock', 'Add items with photo, price, category and stock; mark sold-out; hide whole categories (e.g. Breakfast after 11 am).') + \
      card('check', 'Hand-over', 'Find the student’s order number and mark it handed over, or reject it (automatic refund).') + '</div></div>'
s8b = '<div class="page"><h3 style="margin-top:0">Products</h3>' + desk('h02-products', 'Products with price, stock and status; category controls at the top', 'demoapp.tech/shopadmin/products') + \
    '<div class="cols"><div class="text">' + dots('<b>Ready item</b> — already prepared or packed (dosa, snacks, stationery); handed over as soon as it is verified.',
    '<b>Made to order</b> — cooked after the order; the shop moves it through the cooking steps and the student follows live.',
    'Stock is counted automatically and can never oversell, even when hundreds order at once.') + '</div>' + \
    '<figure class="desk" style="width:80mm;flex:none"><div class="bar"><i></i><i></i><i></i></div><img src="img/h03c-add-product.png"><figcaption>Adding an item: Ready item or Made to order</figcaption></figure></div></div>'
s8c = '<div class="page"><h3 style="margin-top:0">Orders and hand-over</h3>' + desk('h04b-orders-canteen', 'Orders: every paid order with student, items, amount and status, filterable by date', 'demoapp.tech/shopadmin/orders') + \
    desk('h04c-orders-steps', 'Made-to-order kitchen: one tap moves an order to the next step; the student sees it instantly and gets a “food is ready” email', 'demoapp.tech/shopadmin/orders') + '</div>'
s8d = '<div class="page">' + desk('h05-verification', 'Order verification: search the order number the student shows, then Accept (hand over) or Reject (refund)', 'demoapp.tech/shopadmin/order-verification') + \
    '<h3>Shop offers and counter staff</h3><div class="cols"><div class="text">' + desk('h07-offers', 'The shop’s own offers', 'demoapp.tech/shopadmin/offers') + '</div><div class="text">' + \
    desk('h08-sub-admins', 'Adding counter staff accounts', 'demoapp.tech/shopadmin/sub-admins') + '</div></div>' + \
    dots('Shop admins can run their own offers; campus-wide offers are managed by the food office.',
         'Add <b>any number of counter staff</b> with their own logins (name, email, password) and remove them when they leave. Their actions are logged under their own names.') + '</div>'

# 9 ---------------------------------------------------------------
s9 = section(9, 'Counter staff (sub-admins)', 'Counter staff sign in at the same shop admin page but get a shorter menu, suited to working the counter.')
s9 += desk('u02-subadmin-orders', 'A counter staff account: only Products, Orders, Transactions and Offers in the menu', 'demoapp.tech/shopadmin/orders')
s9 += '<div class="grid two">' + card('check', 'Can do', 'See and handle the shop’s orders, update products and stock, see the shop’s transactions and offers.') + \
      card('shield', 'Cannot do', 'See the shop dashboard money totals, use order verification, add or remove staff, or see any other shop.') + '</div>' + \
      box('tip', 'Tip for busy counters', 'Give each counter person their own account rather than sharing the shop admin’s password. If someone leaves, remove only their account.') + '</div>'

# 10 --------------------------------------------------------------
Y, N, P = '<td class="y">✓</td>', '<td class="n">—</td>', '<td class="p">own</td>'
rows = [
    ('Order food, pay, track, bills', Y, N, N, N),
    ('Shop dashboard (sales, open/close shop)', N, N, P, Y),
    ('Products, prices and stock', N, P, P, Y),
    ('Orders and cooking steps', N, P, P, Y),
    ('Order verification (hand-over)', N, N, P, Y),
    ('Transactions', N, P, P, Y),
    ('Offers & coupons', N, P, P, Y),
    ('Add / remove counter staff', N, N, P, Y),
    ('Create shops & shop admins', N, N, N, Y),
    ('All users', N, N, N, Y),
    ('Promotion banners', N, N, N, Y),
    ('Financial reports & analytics', N, N, N, Y),
    ('Activity logs', N, N, N, Y),
    ('College-wide switches & wallet adjustments', N, N, N, Y),
]
s10 = section(10, 'Access at a glance', '“own” means only for their own shop.')
s10 += '<table><tr><th>Feature</th><th style="text-align:center">Student</th><th style="text-align:center">Counter staff</th><th style="text-align:center">Shop admin</th><th style="text-align:center">Main admin</th></tr>' + \
    ''.join(f'<tr><td>{r[0]}</td>{"".join(r[1:])}</tr>' for r in rows) + '</table>'
s10 += box('info', 'Sign-in pages', f'Students: <b>{SITE}</b> · Shop admins & counter staff: <b>{SITE}/shopadmin</b> · Food office: <b>{SITE}/backoffice</b> and <b>{SITE}/admin</b>') + '</div>'

# 11 --------------------------------------------------------------
s11 = section(11, 'Money, safety & reliability')
s11 += '<div class="grid two">' + ''.join([
    card('wallet', 'Payments', 'REC wallet or PayU (UPI, cards, net banking). Every payment is checked with PayU before the order is confirmed; stale payments are re-checked automatically.'),
    card('receipt', 'Automatic refunds', 'Uncollected (expired) or rejected orders go back to the student’s wallet with an email. Offer uses are released too.'),
    card('shield', 'Security checked', 'Roles cannot be faked at sign-up, students cannot change prices, shops cannot see each other’s data, uploads are checked, sign-in attempts are rate-limited.'),
    card('clock', 'Built for rush hour', 'Stock is reserved safely when hundreds order together; order numbers never clash; live updates without refreshing.'),
    card('mail', 'Clear communication', 'Branded emails from REC Food for codes, welcome, order confirmation, food ready and refunds.'),
    card('settings', 'Runs on the college server', 'Hosted on REC’s own server with nightly backups, alongside other college apps without slowing them down.'),
]) + '</div>'
s11 += '<h3>Order statuses</h3><table><tr><th>Status</th><th>Meaning</th></tr>' + ''.join(f'<tr><td><b>{a}</b></td><td>{b}</td></tr>' for a, b in [
    ('Paid · Not verified', 'Paid by the student; waiting to be handed over.'), ('Accepted / cooking / ready', 'Made-to-order steps set by the kitchen.'),
    ('Verified (completed)', 'Handed over at the counter.'), ('Expired', 'Not collected in time — refunded to the wallet.'),
    ('Rejected', 'The shop could not make it — refunded to the wallet.')]) + '</table></div>'

# 12 --------------------------------------------------------------
s12 = section(12, 'Getting started', 'A suggested checklist for launching REC Food on campus.')
s12 += steps('Food office signs in to the back office and reviews the college-wide switches.',
             'Create each shop with its shop admin login; mark kitchens as made-to-order and adjust their steps.',
             'Each shop admin adds the menu with photos, prices and stock, sets opening hours, and adds counter staff.',
             'Add 2–3 promotion banners and a welcome offer (e.g. WELCOME20) to encourage first orders.',
             'Announce ' + SITE + ' to students with the Student Guide; ask them to sign up with their college email.',
             'Watch the overview and reports during the first lunch rush; adjust stock and pickup times as needed.')
s12 += '<div class="grid">' + card('users', 'For students', 'Share the <b>REC Food Student Guide</b> (PDF) on class groups and notice boards.') + \
       card('store', 'For shops', 'A 15-minute walkthrough of sections 8–9 of this document is enough for shop teams.') + \
       card('chart', 'For the office', 'Export the financial report at the end of each week or month for accounts.') + '</div>'
s12 += '<p class="end"><b>REC Food</b> · Rajalakshmi Engineering College · ' + SITE + '</p></div>'

body = toc + s1 + s1b + s2 + s3 + s4 + s5 + s5b + s5c + s6 + s6b + s7 + s8 + s8b + s8c + s8d + s9 + s10 + s11 + s12
open('officials_guide.html', 'w').write(doc('REC Food — Overview for Officials', c, body))
print('officials_guide.html written')
