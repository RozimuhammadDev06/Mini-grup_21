# Modellar 9 guruhga bo'lingan. Quyidagi importlar ularni bitta joydan ochadi:
# from core.models import User, Order, Review ...
from core.models.base.asosiy import (  # noqa: F401
    UserRole,
    CustomerType,
    OrderStatus,
    PaymentStatus,
    PaymentMethod,
    DeliveryMethod,
    StockMovementType,
    DiscountValueType,
    ReviewStatus,
    ReturnStatus,
    PriceType,
    TimestampedModel,
    TimestampedUpdatedModel,
)
from core.models.profile.profil import (  # noqa: F401
    User,
    Company,
    CompanyMember,
    RefreshToken,
    OtpCode,
)
from core.models.address.manzillar import (  # noqa: F401
    Address,
)
from core.models.wishlist.wishlist import (  # noqa: F401
    Cart,
    CartItem,
    WishlistItem,
    ComparisonItem,
)
from core.models.order.buyurtmalar import (  # noqa: F401
    DeliveryZone,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Invoice,
    Shipment,
    Return,
    ReturnItem,
)
from core.models.reviews.sharhlar import (  # noqa: F401
    Review,
    ReviewImage,
    ProductQuestion,
)
from core.models.catalog.katalog import (  # noqa: F401
    Category,
    Brand,
    Unit,
    Supplier,
    Product,
    ProductVariant,
    Attribute,
    AttributeValue,
    CategoryAttribute,
    ProductAttributeValue,
    VariantAttributeValue,
    ProductImage,
    ProductDocument,
    ProductSupplier,
    Price,
    WholesalePriceTier,
    Warehouse,
    Stock,
    StockMovement,
    PurchaseOrder,
    PurchaseOrderItem,
)
from core.models.discount.chegirmalar import (  # noqa: F401
    SellerDiscount,
    PlatformPromoCode,
    DiscountProtectionPolicy,
    AppliedOrderDiscount,
)
from core.models.common.umumiy import (  # noqa: F401
    Notification,
    StockSubscription,
    Banner,
    Setting,
    AuditLog,
)
