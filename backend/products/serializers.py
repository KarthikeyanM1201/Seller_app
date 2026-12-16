from rest_framework import serializers
from .models import Category, Product
from django.contrib.auth import get_user_model

User = get_user_model()


class CategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = Category
        fields = "__all__"


class ProductSerializer(serializers.ModelSerializer):

    seller = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role='seller'), required=False)

    seller_name = serializers.CharField(
        source="seller.username",
        read_only=True
    )

    category_name = serializers.CharField(
        source="category.name",
        read_only=True
    )

    def validate_seller(self, seller):
        request = self.context.get('request')
        if request and getattr(request.user, 'role', None) == 'seller' and seller != request.user:
            raise serializers.ValidationError('You can only assign products to your own seller account.')
        if seller.role != 'seller':
            raise serializers.ValidationError('The selected account is not a seller.')
        return seller

    class Meta:
        model = Product
        fields = [
            "id",
            "seller",
            "seller_name",
            "category",
            "category_name",
            "name",
            "description",
            "price",
            "stock",
            "weight",
            "image",
            "is_available",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "created_at",
            "updated_at",
        ]