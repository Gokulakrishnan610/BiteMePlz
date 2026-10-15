from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0015_alter_shop_image'),
    ]

    operations = [
        migrations.AlterField(
            model_name='transaction',
            name='payment_method',
            field=models.CharField(
                blank=True,
                choices=[('balance', 'Balance'), ('razorpay', 'Razorpay'), ('payu', 'PayU')],
                max_length=50,
                null=True
            ),
        ),
    ]
