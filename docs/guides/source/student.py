from common import *

SITE = 'food.rajalakshmi.org'

c = cover('Student Guide', 'REC Food',
          'Order from campus canteens and shops, pay in seconds and pick up without waiting in the queue.',
          ['Sign up in 2 minutes', 'REC wallet & UPI', 'Offers & coupons', 'Live order tracking'],
          f'<b>{SITE}</b><br>Rajalakshmi Engineering College, Thandalam, Chennai',
          'Version 1.0 · December 2026')

toc = '''<div class="page toc"><h2>What’s inside</h2><ol>
<li>Welcome to REC Food <span>what you can do</span></li>
<li>Create your account <span>sign up, verify email, sign in</span></li>
<li>Find food on the home page <span>banners, search, shops</span></li>
<li>Choose items in a shop <span>menu, deals, adding to cart</span></li>
<li>Your cart, offers & coupons <span>bill details and savings</span></li>
<li>Pay for your order <span>REC wallet or UPI / cards</span></li>
<li>Collect your food <span>order number, live tracking</span></li>
<li>My orders & bills <span>history and receipts</span></li>
<li>Your account & wallet <span>profile, spending, password</span></li>
<li>Good to know <span>refunds, emails, rules</span></li>
<li>Questions & help <span>quick answers</span></li>
</ol>
<div class="box tip" style="margin-top:10mm"><b class="t">Open REC Food</b>Visit <b>''' + SITE + '''</b> on your phone or laptop. No app store needed — you can also add it to your home screen like an app (see section 10).</div>
<p class="small" style="margin-top:6mm">Screens in this guide come from a demo with sample students, shops and prices. Your canteen’s menu, prices and offers may differ.</p></div>'''

s1 = section(1, 'Welcome to REC Food', 'REC Food is the college’s own food ordering portal. Order from the canteens and campus shops from anywhere on campus, pay instantly, and walk up to the counter only when your food is ready.')
s1 += '<div class="grid">' + ''.join([
    card('store', 'All campus shops', 'Canteens, food court, juice corner and stationery — menus, prices and what’s available right now.'),
    card('wallet', 'Pay in seconds', 'Use your REC wallet balance, or pay by UPI, card or net banking.'),
    card('tag', 'Offers & coupons', 'Automatic discounts and coupon codes, shown clearly before you pay.'),
    card('chef', 'Made-to-order tracking', 'For food cooked after you order, watch every step: accepted, cooking, ready.'),
    card('receipt', 'Bills & history', 'Every order with its bill, ready whenever you need it.'),
    card('mail', 'Email updates', 'Confirmation, “food is ready” and refund emails, automatically.'),
]) + '</div>'
s1 += '<h3>How it works</h3><div class="flow"><div><b>1. Pick</b>Choose a shop and add items</div><div class="arrow">›</div><div><b>2. Pay</b>Wallet or UPI, offers applied</div><div class="arrow">›</div><div><b>3. Wait smart</b>Get your order number; track it live</div><div class="arrow">›</div><div><b>4. Collect</b>Show the number at the counter</div></div>'
s1 += box('ok', 'Your money is safe', 'If you don’t collect an order before it expires, or a shop can’t make it, the full amount goes back to your REC wallet automatically.') + '</div>'

s2 = section(2, 'Create your account', 'You need an account once. Use your college email address.')
s2 += '<div class="cols"><div class="text"><h3>Sign up</h3>' + steps(
    'Open <b>' + SITE + '</b> and tap <b>Register here</b> on the sign-in screen.',
    'Choose <b>Student</b> (teaching and non-teaching staff choose <b>Staff</b> and enter their staff code).',
    'Enter your <b>full name</b> and <b>roll number</b>.',
    'Pick your <b>Year</b> and <b>Department</b>. The department list has search: type “CSE”, “AI”, “Mech”… and tap your programme. UG, PG and Ph.D. programmes are grouped.',
    'Enter your <b>email</b>, create a <b>password</b> (at least 6 characters) and confirm it.',
    'Tap <b>Create Account</b>.') + '</div>' + phone('s02b-register-filled', 'The sign-up form, filled in', 'lg') + '</div>'
s2 += phones(phone('s02-register', 'Year picker done; Department next', 'sm'), phone('s03-department-search', 'Search your programme', 'sm'), phone('s04-otp', 'Enter the 6-digit code from your email', 'sm'))
s2 += '<h3>Verify your email</h3>' + steps(
    'We email you a <b>6-digit code</b> (from “REC Food”). It is valid for 6 minutes — check Spam/Promotions if you don’t see it.',
    'Type the code and tap <b>Verify OTP</b>. Didn’t get it? Tap <b>Resend OTP</b>.',
    'Done! You’ll also receive a short <b>Welcome to REC Food</b> email.')
s2 += box('warn', 'Never share your code', 'REC Food staff will never ask for your OTP or password.') + '</div>'

s2b = '<div class="page">' + '<div class="cols"><div class="text"><h3 style="margin-top:0">Sign in</h3>' + steps(
    'Open ' + SITE + ' and enter your email and password.', 'Tap <b>Sign In</b>. You stay signed in on your phone.') + \
    '<h3>Forgot your password?</h3>' + steps('Tap <b>Forgot your password?</b> on the sign-in screen.', 'Enter your email and tap <b>Send Reset OTP</b>.',
    'Enter the code from the “Reset your password” email, then choose a new password.') + \
    box('info', '', 'You can also change your password any time from <b>Account → Change password</b>.') + '</div>' + \
    phones(phone('s01-login', 'Sign in', 'sm'), phone('s19-forgot', 'Reset your password', 'sm')) + '</div></div>'

s3 = section(3, 'Find food on the home page', 'After signing in you land on the home page.')
s3 += phones(phone('s05-home', 'Promotions slideshow, search and categories'), phone('s06-home-shops', 'Recent shops and all shops'), phone('s06b-menu', 'Menu: profile, orders, cart'))
s3 += dots('<b>Promotions</b> at the top change every few seconds — canteen deals, club events and college notices. Swipe them, or tap one to open its shop, page or website.',
           '<b>Search</b> finds shops and items by name (“dosa”, “juice”, “notebook”).',
           '<b>Categories</b> — Breakfast, Lunch, Beverages, Snacks, Stationery… — filter the list.',
           'Each shop shows its location, rating, preparation time, <b>Open/Closed</b> status and how long it stays open (“Closes in 2h 15m”). Closed shops are greyed out.',
           'The <b>menu (≡)</b> in the top bar opens your Profile, My Orders and Cart.')
s3 += '</div>'

s4 = section(4, 'Choose items in a shop', 'Tap a shop to see its full menu.')
s4 += phones(phone('s07-shop', 'Shop page with “Deals for you”'), phone('s08-shop-added', 'Items added — the bag shows your total'))
s4 += dots('<b>Deals for you</b> at the top lists the shop’s offers. Tap a coupon code to copy it.',
           'Tap <b>ADD</b> to add an item; use <b>−</b> and <b>+</b> to change the quantity.',
           'Items marked <span class="badge">Made to order</span> are cooked after you order — you can follow their progress live.',
           'Use the <b>search bar</b> and <b>filter</b> at the bottom to find items in this shop.',
           'Your bag at the bottom shows items and total. Tap <b>View bag</b> to go to the cart.')
s4 += box('tip', 'One shop per order', 'Each order is from one shop. If your cart has items from two shops, the cart lets you pay for one shop at a time.') + '</div>'

s5 = section(5, 'Your cart, offers & coupons', 'The cart shows exactly what you’ll pay before you pay it.')
s5 += phones(phone('s09-cart', 'Items with quantity buttons', 'sm'), phone('s10-cart-offers', '“Add ₹5 more” tip', 'sm'), phone('s10b-cart-offer-applied', 'Offer applied automatically', 'sm'))
s5 += '<div class="cols"><div class="text">' + dots(
    '<b>Change quantities</b> with − / +, or remove an item. <b>Add more items</b> takes you back to the shop.',
    '<b>Automatic offers</b> apply by themselves — the best one for your cart wins. If you’re close, you’ll see a tip like “Add ₹5 more to get 10% off”.',
    '<b>Coupon codes</b>: type a code (e.g. WELCOME20) and tap <b>Apply</b>, or tap Apply next to an offer in the list. Some coupons can be used only once.',
    '<b>Bill details</b> show Item total, Offer discount and <b>To pay</b>, plus how much you’re saving.',
    'Prices are checked again when you pay. If a price changed, the cart updates and asks you to check again.') + \
    '</div>' + phone('s11-cart-bill', 'Bill details and the pay bar', 'sm') + '</div></div>'

s6 = section(6, 'Pay for your order', 'Tap <b>Proceed to pay</b> at the bottom of the cart.')
s6 += phones(phone('s12-pay-sheet', 'Choose how to pay'), phone('s13-success', 'Order placed!'))
s6 += '<div class="grid two">' + card('wallet', 'REC Wallet', 'Pays instantly from your wallet balance — no extra step. If your balance is too low, it shows how much more you need.') + \
      card('phone', 'UPI, cards & net banking', 'Opens the secure PayU payment page. After paying you come straight back to REC Food and see “Payment successful!”.') + '</div>'
s6 += steps('Tick the box to confirm you’ll collect your order before it expires.', 'Tap <b>REC Wallet</b> or <b>UPI, cards & net banking</b>.',
            'You’ll see <b>Order placed!</b> with what you saved, and your order opens.')
s6 += box('info', 'Paid but the order still says pending?', 'Rare, but if a UPI payment took long, open the order and tap <b>Verify PayU Payment</b>. REC Food also checks with PayU automatically every few minutes — you never lose money.') + '</div>'

s7 = section(7, 'Collect your food', 'Your order page has everything you need at the counter.')
s7 += phones(phone('s14-order-placed', 'Your order number and items'), phone('s15-progress', 'Live progress for made-to-order food'))
s7 += dots('<b>Order number</b> (e.g. #20261215-0060): show it at the counter. The shop marks the order as handed over.',
           '<b>Valid until</b>: collect before this time. It is the shop’s pickup window or its closing time, whichever is earlier.',
           '<b>Made-to-order food</b> shows <b>Order Progress</b>: Order placed → Order accepted → Started cooking → Food ready for pickup → Picked up. It updates by itself — no need to refresh — and you also get a “Your food is ready” email.',
           'You get an <b>Order confirmed</b> email with your order number and bill.')
s7 += box('ok', 'Not collected in time?', 'The order expires and the full amount you paid goes back to your REC wallet automatically, with a refund email. The same happens if the shop can’t make your order.') + '</div>'

s8 = section(8, 'My orders & bills', 'Open <b>My Orders</b> from the menu or your account.')
s8 += phones(phone('s16-orders', 'All your orders, newest first'), phone('s17-bill', 'A bill with the offer discount'))
s8 += dots('Each order shows its number, date, items, amount and status: <b>Awaiting verification</b> (paid, not collected yet), <b>Completed</b>, <b>Expired</b>.',
           '<b>View Order Details</b> opens the order page; <b>Bill</b> shows a printable bill with item total, offer discount and amount paid.',
           'Unpaid orders (e.g. a UPI payment you didn’t finish) can be cancelled from here; their items go back on sale.') + '</div>'

s9 = section(9, 'Your account & wallet', 'Tap <b>Profile</b> in the menu.')
s9 += phones(phone('s18-account', 'Profile, REC wallet and quick stats'), phone('s18b-account-bottom', 'Shortcuts, spending and log out'))
s9 += dots('<b>Profile card</b>: your name, email, roll number, year and department.',
           '<b>REC Wallet</b>: your balance, usable at every campus shop. Wallet money is added by the college food office, and refunds land here automatically.',
           '<b>Quick stats</b>: total spent, this month and number of orders.',
           '<b>Shortcuts</b>: My Orders, Cart, Browse shops and Change password.',
           '<b>Your spending</b>: where you spend most and your favourite items.',
           '<b>Log out</b> at the bottom — do this on shared computers.') + '</div>'

s10 = section(10, 'Good to know')
s10 += '<h3>Refunds and your wallet</h3><table><tr><th>What happens</th><th>Where the money goes</th></tr>' + \
       '<tr><td>You don’t collect the order before it expires</td><td>Full amount back to your REC wallet, automatically</td></tr>' + \
       '<tr><td>The shop can’t make your order (rejected)</td><td>Full amount back to your REC wallet, automatically</td></tr>' + \
       '<tr><td>You paid by UPI but the items sold out meanwhile</td><td>Credited to your REC wallet</td></tr>' + \
       '<tr><td>Your order was handed over to you</td><td>No refund (you have your food)</td></tr></table>'
s10 += '<h3>Emails you’ll receive</h3><table><tr><th>Email</th><th>When</th></tr>' + ''.join(
    f'<tr><td>{a}</td><td>{b}</td></tr>' for a, b in [
        ('Your REC Food code', 'When you sign up (6-digit code)'), ('Welcome to REC Food', 'After your email is verified'),
        ('Reset your password', 'When you use “Forgot password”'), ('Order confirmed', 'After every paid order — with your order number and bill'),
        ('Your food is ready', 'When a made-to-order shop marks your food ready'), ('Refund added to your wallet', 'When an order is refunded')]) + '</table>'
s10 += '<h3>Add REC Food to your home screen</h3>' + dots('<b>Android (Chrome)</b>: open ' + SITE + ' → tap <b>Install</b> when asked, or ⋮ menu → <b>Add to Home screen</b>.',
       '<b>iPhone (Safari)</b>: open ' + SITE + ' → Share button → <b>Add to Home Screen</b>.')
s10 += box('tip', 'Ordering paused?', 'During exams or special days the college can pause ordering, or limit it to some years or departments. The app tells you when this happens.') + '</div>'

s11 = section(11, 'Questions & help')
faq = [('I didn’t get the sign-up code.', 'Wait a minute and check Spam/Promotions. Then tap Resend OTP. Codes are valid for 6 minutes.'),
       ('Can I order from two shops at once?', 'Yes, as two separate orders — the cart lets you pay for one shop, then the other.'),
       ('How do I add money to my wallet?', 'Wallet top-ups are done by the college food office. You can always pay by UPI or card instead.'),
       ('My coupon says “already used”.', 'Some coupons are limited to one use per student, or to a minimum order amount.'),
       ('I paid by UPI but don’t see my order.', 'Open My Orders → the order → Verify PayU Payment. If the money was taken, the order is confirmed (or refunded to your wallet).'),
       ('The shop is closed / greyed out.', 'It is outside its ordering hours. The shop card shows when it opens or closes.'),
       ('I forgot to collect my food.', 'Nothing to do — the amount comes back to your REC wallet automatically.')]
s11 += ''.join(f'<div class="box tip"><b class="t">{q}</b>{a}</div>' for q, a in faq)
s11 += '<p class="end"><b>REC Food</b> · Rajalakshmi Engineering College · ' + SITE + '<br>Need help? Contact the college food committee office.</p></div>'

open('student_guide.html', 'w').write(doc('REC Food — Student Guide', c, toc + s1 + s2 + s2b + s3 + s4 + s5 + s6 + s7 + s8 + s9 + s10 + s11))
print('student_guide.html written')
